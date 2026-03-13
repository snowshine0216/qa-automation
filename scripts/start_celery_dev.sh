#!/bin/bash

# Celery Development Environment Startup Script
# This script starts Celery worker and related services for local development

# ============================================================================
# Configuration
# ============================================================================

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default configuration
DEFAULT_QUEUES="default,aba"
DEFAULT_LOGLEVEL="info"
DEFAULT_CONCURRENCY=1
DEFAULT_POOL="solo"

# ============================================================================
# Helper Functions
# ============================================================================

print_header() {
    echo ""
    echo -e "${BLUE}================================================${NC}"
    echo -e "${BLUE}  Celery Development Environment${NC}"
    echo -e "${BLUE}================================================${NC}"
    echo ""
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

# ============================================================================
# Environment Check Functions
# ============================================================================

check_project_directory() {
    echo -n "Checking project directory... "
    
    # Get script directory and navigate to project root
    local script_dir
    script_dir="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
    local project_dir
    project_dir="$(dirname "$script_dir")"
    
    cd "$project_dir" || exit 1
    
    if [ ! -f "manage.py" ]; then
        echo ""
        print_error "manage.py not found"
        print_info "Please ensure you're in the correct project directory"
        exit 1
    fi
    
    print_success "Found ($(pwd))"
}

check_conda_environment() {
    echo -n "Checking Conda environment... "
    
    if [ -z "$CONDA_DEFAULT_ENV" ]; then
        echo ""
        print_warning "No Conda environment active"
        print_info "Recommended: source .venv/bin/activate"
        return 1
    elif [ "$CONDA_DEFAULT_ENV" != "qm313" ]; then
        echo ""
        print_warning "Active: $CONDA_DEFAULT_ENV (expected: qm313)"
        return 1
    else
        print_success "qm313"
        return 0
    fi
}

check_redis() {
    echo -n "Checking Redis... "
    
    if redis-cli ping > /dev/null 2>&1; then
        print_success "Running"
        return 0
    else
        echo ""
        print_error "Redis is not running"
        echo ""
        print_info "Start Redis with one of these commands:"
        echo "  - redis-server"
        echo "  - brew services start redis (macOS)"
        echo "  - sudo systemctl start redis (Linux)"
        return 1
    fi
}

check_celery_installed() {
    echo -n "Checking Celery installation... "
    
    if ! command -v celery &> /dev/null; then
        echo ""
        print_error "Celery not found"
        print_info "Install with: pip install celery"
        return 1
    fi
    
    local version
    version=$(celery --version 2>/dev/null | head -1)
    print_success "$version"
    return 0
}

# ============================================================================
# Celery Management Functions
# ============================================================================

check_existing_workers() {
    local existing_pids
    existing_pids=$(pgrep -f "celery.*quality_management.*worker" 2>/dev/null)
    
    if [ -n "$existing_pids" ]; then
        echo ""
        print_warning "Existing Celery workers detected:"
        ps -p "$existing_pids" -o pid,command 2>/dev/null | head -5
        echo ""
        read -p "Stop existing workers first? (y/N): " confirm
        if [[ "$confirm" =~ ^[Yy]$ ]]; then
            stop_celery_workers
        fi
    fi
}

stop_celery_workers() {
    print_info "Stopping existing Celery workers..."
    
    pkill -f "celery.*quality_management.*worker" 2>/dev/null
    sleep 2
    
    # Force kill if still running
    if pgrep -f "celery.*quality_management.*worker" > /dev/null 2>&1; then
        print_warning "Force stopping workers..."
        pkill -9 -f "celery.*quality_management.*worker" 2>/dev/null
        sleep 1
    fi
    
    print_success "Workers stopped"
}

start_celery_worker() {
    local queues=$1
    local loglevel=$2
    local concurrency=$3
    local pool=$4
    local background=$5
    
    echo ""
    print_info "Starting Celery worker with:"
    echo "  - Queues: $queues"
    echo "  - Log level: $loglevel"
    echo "  - Concurrency: $concurrency"
    echo "  - Pool: $pool"
    echo ""
    
    local celery_cmd="celery -A quality_management worker"
    celery_cmd+=" --loglevel=$loglevel"
    celery_cmd+=" --pool=$pool"
    celery_cmd+=" -Q $queues"
    
    if [ "$concurrency" != "auto" ] && [ "$pool" != "solo" ]; then
        celery_cmd+=" --concurrency=$concurrency"
    fi
    
    if [ "$background" = true ]; then
        print_info "Starting in background mode..."
        celery_cmd+=" --detach --pidfile=celery.pid --logfile=logs/celery.log"
        eval "$celery_cmd"
        
        sleep 2
        if [ -f "celery.pid" ]; then
            local pid
            pid=$(cat celery.pid)
            print_success "Celery worker started (PID: $pid)"
            print_info "Logs: logs/celery.log"
        else
            print_error "Failed to start Celery worker"
            exit 1
        fi
    else
        print_info "Starting in foreground mode (Ctrl+C to stop)..."
        echo ""
        eval "$celery_cmd"
    fi
}

start_flower() {
    echo ""
    print_info "Starting Flower (Celery monitoring)..."
    
    local flower_cmd="celery -A quality_management flower --port=5555"
    
    # Start in background
    nohup $flower_cmd > logs/flower.log 2>&1 &
    local flower_pid=$!
    
    sleep 2
    if kill -0 $flower_pid 2>/dev/null; then
        print_success "Flower started (PID: $flower_pid)"
        print_info "Open http://localhost:5555 to monitor tasks"
    else
        print_warning "Flower may have failed to start. Check logs/flower.log"
    fi
}

# ============================================================================
# Main Script
# ============================================================================

show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -h, --help           Show this help message"
    echo "  -q, --queues QUEUES  Comma-separated queue names (default: $DEFAULT_QUEUES)"
    echo "  -l, --loglevel LEVEL Log level: debug, info, warning, error (default: $DEFAULT_LOGLEVEL)"
    echo "  -c, --concurrency N  Number of worker processes (default: $DEFAULT_CONCURRENCY)"
    echo "  -p, --pool POOL      Pool type: solo, prefork, gevent (default: $DEFAULT_POOL)"
    echo "  -b, --background     Run in background (detached)"
    echo "  -f, --flower         Also start Flower monitoring"
    echo "  -s, --stop           Stop running Celery workers"
    echo "  --skip-checks        Skip environment checks"
    echo ""
    echo "Examples:"
    echo "  $0                         # Start with defaults (foreground)"
    echo "  $0 -b                      # Start in background"
    echo "  $0 -q default,aba,email    # Custom queues"
    echo "  $0 -l debug                # Debug logging"
    echo "  $0 -b -f                   # Background with Flower"
    echo "  $0 -s                      # Stop all workers"
}

main() {
    local queues=$DEFAULT_QUEUES
    local loglevel=$DEFAULT_LOGLEVEL
    local concurrency=$DEFAULT_CONCURRENCY
    local pool=$DEFAULT_POOL
    local background=false
    local start_flower=false
    local stop_only=false
    local skip_checks=false
    
    # Parse arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_usage
                exit 0
                ;;
            -q|--queues)
                queues="$2"
                shift 2
                ;;
            -l|--loglevel)
                loglevel="$2"
                shift 2
                ;;
            -c|--concurrency)
                concurrency="$2"
                shift 2
                ;;
            -p|--pool)
                pool="$2"
                shift 2
                ;;
            -b|--background)
                background=true
                shift
                ;;
            -f|--flower)
                start_flower=true
                shift
                ;;
            -s|--stop)
                stop_only=true
                shift
                ;;
            --skip-checks)
                skip_checks=true
                shift
                ;;
            *)
                print_error "Unknown option: $1"
                show_usage
                exit 1
                ;;
        esac
    done
    
    print_header
    
    # Handle stop command
    if [ "$stop_only" = true ]; then
        stop_celery_workers
        exit 0
    fi
    
    # Environment checks
    if [ "$skip_checks" = false ]; then
        echo "Environment Checks:"
        echo "-------------------"
        check_project_directory
        check_conda_environment
        check_celery_installed || exit 1
        check_redis || exit 1
        check_existing_workers
    else
        # Still need to change to project directory
        local script_dir
        script_dir="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
        cd "$(dirname "$script_dir")" || exit 1
    fi
    
    # Ensure logs directory exists
    mkdir -p logs
    
    # Start Flower if requested
    if [ "$start_flower" = true ]; then
        start_flower
    fi
    
    # Start Celery worker
    start_celery_worker "$queues" "$loglevel" "$concurrency" "$pool" "$background"
}

# Run main function
main "$@"

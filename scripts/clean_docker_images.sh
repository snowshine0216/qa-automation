#!/bin/bash

# Docker Image Cleanup Script
# This script removes dangling (untagged) Docker images to free up disk space

# ============================================================================
# Configuration
# ============================================================================

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# ============================================================================
# Helper Functions
# ============================================================================

print_header() {
    echo ""
    echo -e "${BLUE}================================================${NC}"
    echo -e "${BLUE}  Docker Image Cleanup Utility${NC}"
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
# Docker Check Functions
# ============================================================================

check_docker() {
    echo -n "Checking Docker daemon... "
    if ! docker info > /dev/null 2>&1; then
        echo ""
        print_error "Docker is not running or not accessible"
        echo "Please start Docker and try again"
        exit 1
    fi
    print_success "Running"
}

# ============================================================================
# Cleanup Functions
# ============================================================================

get_dangling_images() {
    docker images -f "dangling=true" -q
}

show_dangling_images() {
    echo ""
    print_info "Dangling images (tagged as <none>):"
    echo ""
    
    local dangling_count
    dangling_count=$(docker images -f "dangling=true" -q | wc -l | tr -d ' ')
    
    if [ "$dangling_count" -eq 0 ]; then
        print_success "No dangling images found"
        return 1
    fi
    
    # Show dangling images with details
    docker images -f "dangling=true" --format "table {{.ID}}\t{{.Size}}\t{{.CreatedSince}}"
    echo ""
    print_info "Total dangling images: $dangling_count"
    
    # Calculate total size
    local total_size
    total_size=$(docker images -f "dangling=true" --format "{{.Size}}" | \
        awk '{
            size=$1;
            unit=substr(size, length(size)-1);
            num=substr(size, 1, length(size)-2);
            if (unit == "GB") total += num * 1024;
            else if (unit == "MB") total += num;
            else if (unit == "KB" || unit == "kB") total += num / 1024;
        }
        END {
            if (total >= 1024) printf "%.2f GB", total/1024;
            else printf "%.2f MB", total;
        }')
    
    print_info "Total space to reclaim: ~$total_size"
    return 0
}

remove_dangling_images() {
    local force_mode=$1
    
    echo ""
    print_info "Removing dangling images..."
    
    local removed_count=0
    local failed_count=0
    
    for image_id in $(get_dangling_images); do
        if docker rmi "$image_id" > /dev/null 2>&1; then
            print_success "Removed: $image_id"
            ((removed_count++))
        else
            print_warning "Failed to remove: $image_id (may be in use)"
            ((failed_count++))
        fi
    done
    
    echo ""
    echo "=========================================="
    print_info "Cleanup Summary:"
    print_success "Removed: $removed_count images"
    
    if [ "$failed_count" -gt 0 ]; then
        print_warning "Failed: $failed_count images"
        echo ""
        print_info "Tip: Use --force to remove images forcefully"
    fi
}

# ============================================================================
# Main Script
# ============================================================================

show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -h, --help      Show this help message"
    echo "  -l, --list      List dangling images without removing"
    echo "  -y, --yes       Skip confirmation prompt"
    echo "  -f, --force     Force remove images (use with caution)"
    echo "  -a, --all       Also prune unused images (not just dangling)"
    echo ""
    echo "Examples:"
    echo "  $0              # Interactive cleanup of dangling images"
    echo "  $0 --list       # Show dangling images only"
    echo "  $0 --yes        # Remove dangling images without prompt"
    echo "  $0 --all        # Prune all unused images"
}

main() {
    local list_only=false
    local skip_confirm=false
    local force_mode=false
    local prune_all=false
    
    # Parse arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                show_usage
                exit 0
                ;;
            -l|--list)
                list_only=true
                shift
                ;;
            -y|--yes)
                skip_confirm=true
                shift
                ;;
            -f|--force)
                force_mode=true
                shift
                ;;
            -a|--all)
                prune_all=true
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
    check_docker
    
    # Handle --all (prune all unused images)
    if [ "$prune_all" = true ]; then
        echo ""
        print_info "This will remove ALL unused images, not just dangling ones"
        
        if [ "$skip_confirm" = false ]; then
            read -p "Are you sure? (y/N): " confirm
            if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
                print_warning "Cancelled"
                exit 0
            fi
        fi
        
        echo ""
        docker image prune -a -f
        print_success "Cleanup complete"
        exit 0
    fi
    
    # Show dangling images
    if ! show_dangling_images; then
        exit 0
    fi
    
    # List only mode
    if [ "$list_only" = true ]; then
        exit 0
    fi
    
    # Confirm removal
    if [ "$skip_confirm" = false ]; then
        echo ""
        read -p "Remove these dangling images? (y/N): " confirm
        if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
            print_warning "Cancelled"
            exit 0
        fi
    fi
    
    # Remove images
    remove_dangling_images "$force_mode"
    
    echo ""
    print_success "Cleanup complete!"
}

# Run main function
main "$@"

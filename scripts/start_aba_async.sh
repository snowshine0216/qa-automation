#!/bin/bash

# ABA Async Workflow - Quick Start Script
# This script helps start all required services for testing

echo "🚀 ABA Async Workflow - Quick Start"
echo "===================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if Redis is running
echo -n "Checking Redis... "
if redis-cli ping > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Running${NC}"
else
    echo -e "${RED}✗ Not running${NC}"
    echo -e "${YELLOW}Please start Redis: redis-server${NC}"
    exit 1
fi

# Check if in correct directory
if [ ! -f "manage.py" ]; then
    echo -e "${RED}Error: Please run this script from the project root directory${NC}"
    exit 1
fi

echo ""
echo "📋 Starting services..."
echo ""

# Function to start service in new terminal
start_service() {
    local name=$1
    local command=$2
    
    echo "Starting $name..."
    
    # For macOS
    if [[ "$OSTYPE" == "darwin"* ]]; then
        osascript -e "tell application \"Terminal\" to do script \"cd $(pwd) && $command\""
    # For Linux with gnome-terminal
    elif command -v gnome-terminal &> /dev/null; then
        gnome-terminal -- bash -c "cd $(pwd) && $command; exec bash"
    # For Linux with xterm
    elif command -v xterm &> /dev/null; then
        xterm -e "cd $(pwd) && $command; bash" &
    else
        echo -e "${YELLOW}Cannot auto-start $name. Please run manually:${NC}"
        echo "  $command"
    fi
}

# Start Celery worker (listens to default and aba queues)
echo "1️⃣  Starting Celery Worker..."
start_service "Celery Worker" "celery -A quality_management worker --loglevel=info --pool=solo -Q default,aba"
sleep 2

# Start Django server
echo "2️⃣  Starting Django Server..."
start_service "Django Server" "python manage.py runserver"
sleep 2

echo ""
echo -e "${GREEN}✅ All services started!${NC}"
echo ""
echo "📖 Next Steps:"
echo "  1. Wait for services to fully start (~10 seconds)"
echo "  2. Open browser: http://localhost:8000/aba/test-analysis/"
echo "  3. Enter build number and click 'Full Workflow'"
echo "  4. Watch the console panel for real-time progress!"
echo ""
echo "📚 Documentation: docs/features/ABA_ASYNC_WORKFLOW_TESTING.md"
echo ""
echo -e "${YELLOW}Note: Check the new terminal windows for service logs${NC}"

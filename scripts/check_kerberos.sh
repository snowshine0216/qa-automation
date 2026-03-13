#!/bin/bash

# Kerberos Ticket Health Check Script
# Run this to diagnose Kerberos authentication issues

echo "================================================"
echo "Kerberos Ticket Health Check"
echo "================================================"
echo ""

# Check if klist is available
if ! command -v klist &> /dev/null; then
    echo "❌ ERROR: klist command not found"
    echo "   Kerberos tools may not be installed"
    exit 1
fi

echo "📋 Current Kerberos Ticket Status:"
echo "------------------------------------------------"

# Check if ticket exists
if klist -s 2>/dev/null; then
    echo "✅ Kerberos ticket found"
    echo ""
    
    # Show detailed ticket info
    klist
    
    echo ""
    echo "------------------------------------------------"
    
    # Extract and display expiration time
    EXPIRY=$(klist | grep "Expires:" | head -n 1 | awk '{print $3, $4}')
    if [ -n "$EXPIRY" ]; then
        echo "⏰ Ticket expires: $EXPIRY"
        
        # Check if ticket is about to expire (within 1 hour)
        EXPIRY_EPOCH=$(date -j -f "%m/%d/%Y %H:%M:%S" "$EXPIRY" +%s 2>/dev/null || echo 0)
        NOW_EPOCH=$(date +%s)
        TIME_LEFT=$((EXPIRY_EPOCH - NOW_EPOCH))
        
        if [ $TIME_LEFT -lt 0 ]; then
            echo "❌ WARNING: Ticket has EXPIRED!"
            echo "   Run: kinit <username>@<REALM>"
        elif [ $TIME_LEFT -lt 3600 ]; then
            MINUTES_LEFT=$((TIME_LEFT / 60))
            echo "⚠️  WARNING: Ticket expires in $MINUTES_LEFT minutes"
            echo "   Consider renewing: kinit -R"
        else
            HOURS_LEFT=$((TIME_LEFT / 3600))
            echo "✅ Ticket valid for ~$HOURS_LEFT hours"
        fi
    fi
else
    echo "❌ No Kerberos ticket found or ticket expired"
    echo ""
    echo "To obtain a ticket, run:"
    echo "   kinit <your_username>@<YOUR_REALM>"
    echo ""
    echo "Example:"
    echo "   kinit jdoe@EXAMPLE.COM"
fi

echo ""
echo "================================================"
echo "Database Connection Test"
echo "================================================"

# Check if psql is available
if command -v psql &> /dev/null; then
    echo ""
    echo "Testing connection to PostgreSQL..."
    
    # Try to connect (will use Kerberos ticket)
    DB_HOST="${DB_HOST:-10.23.35.208}"
    DB_PORT="${DB_PORT:-8069}"
    DB_NAME="${DB_NAME:-quality_management}"
    
    echo "Host: $DB_HOST:$DB_PORT"
    echo "Database: $DB_NAME"
    echo ""
    
    # Test connection
    if psql -h "$DB_HOST" -p "$DB_PORT" -d "$DB_NAME" -c "SELECT version();" 2>&1 | grep -q "PostgreSQL"; then
        echo "✅ Database connection successful!"
    else
        echo "❌ Database connection failed"
        echo ""
        echo "Possible issues:"
        echo "  1. Kerberos ticket expired or invalid"
        echo "  2. Database server not accessible"
        echo "  3. Too many connections to database"
        echo ""
        echo "Try:"
        echo "  1. Renew Kerberos ticket: kinit <username>@<REALM>"
        echo "  2. Check database server is running"
        echo "  3. Ask DBA to check connection limit"
    fi
else
    echo "ℹ️  psql not found - skipping database connection test"
fi

echo ""
echo "================================================"
echo "Quick Fix Commands"
echo "================================================"
echo ""
echo "To renew your Kerberos ticket:"
echo "  kinit <your_username>@<YOUR_REALM>"
echo ""
echo "To check ticket status anytime:"
echo "  klist"
echo ""
echo "To destroy old ticket and get new one:"
echo "  kdestroy && kinit <your_username>@<YOUR_REALM>"
echo ""
echo "================================================"

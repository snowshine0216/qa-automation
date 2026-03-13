# Token Management Guide

This document outlines the token management process for the Quality Management Dashboard. Several tokens require annual renewal and must be updated in the `.env` file to maintain system functionality.

## Annual Token Renewal Schedule

**Important**: The following tokens expire annually and must be renewed before expiration to prevent service disruptions.

### 1. JFrog Token

**Expiration**: Annual renewal required
**Source**: [JFrog User Profile](https://jfrog.internal.microstrategy.com/ui/user_profile)

#### Renewal Process:
1. Navigate to [JFrog User Profile](https://jfrog.internal.microstrategy.com/ui/user_profile)
2. Log in with your MicroStrategy credentials
3. Go to the API Tokens section
4. Generate a new API token
5. Copy the new token
6. Update the `.env` file with the new token value

#### Environment Variable:
```bash
JFROG_API_TOKEN=your_new_jfrog_token_here
```

### 2. Jira/Confluence Token

**Expiration**: Quarterly renewal required
**Source**: [Atlassian API Tokens](https://id.atlassian.com/manage-profile/security/api-tokens)

#### Renewal Process:
1. Navigate to [Atlassian API Tokens](https://id.atlassian.com/manage-profile/security/api-tokens)
2. Log in with your Atlassian account
3. Click "Create API token"
4. Provide a descriptive label (e.g., "Quality Management Dashboard - 2024")
5. Copy the generated token
6. Update the `.env` file with the new token value

#### Environment Variables:
```bash
JIRA_API_TOKEN=your_new_jira_token_here
CONFLUENCE_API_TOKEN=your_new_confluence_token_here
```

## Token Update Process

### Step 1: Generate New Tokens
- Follow the renewal process for each token type above
- Ensure you have the new token values ready

### Step 2: Update Environment File
1. Locate the `.env` file in the project root
2. Update the relevant token variables:
   ```bash
   # JFrog Token
   JFROG_API_TOKEN=new_jfrog_token_value
   
   # Jira/Confluence Tokens
   JIRA_API_TOKEN=new_jira_token_value
   CONFLUENCE_API_TOKEN=new_confluence_token_value
   ```

### Step 3: Restart Services
After updating the tokens, restart the application services:
```bash
# For Docker deployment
docker compose down
docker compose up -d

# For local development
python manage.py runserver
```

### Step 4: Verify Token Functionality
Test the updated tokens by:
1. Checking application logs for authentication errors
2. Verifying that JFrog API calls work correctly
3. Testing Jira/Confluence integrations
4. Running health checks: `python health_check.py`

## Token Security Best Practices

### 1. Secure Storage
- Never commit tokens to version control
- Store tokens in `.env` file (which should be in `.gitignore`)
- Use environment variables in production

### 2. Access Control
- Limit token permissions to minimum required scope
- Use descriptive labels for token identification
- Regularly audit token usage

### 3. Monitoring
- Set up alerts for token expiration (30 days before)
- Monitor application logs for authentication failures
- Keep track of token creation dates

## Troubleshooting

### Common Issues

#### Token Expired Error
**Symptoms**: 401 Unauthorized errors, authentication failures
**Solution**: Generate new tokens and update `.env` file

#### Invalid Token Error
**Symptoms**: 403 Forbidden errors, API access denied
**Solution**: Verify token format and permissions

#### Service Connection Issues
**Symptoms**: External service timeouts, connection refused
**Solution**: Check network connectivity and service availability

### Verification Commands
```bash
# Test JFrog connectivity
curl -H "Authorization: Bearer $JFROG_API_TOKEN" \
     https://jfrog.internal.microstrategy.com/api/system/ping

# Test Jira connectivity
curl -H "Authorization: Bearer $JIRA_API_TOKEN" \
     https://your-domain.atlassian.net/rest/api/3/myself
```

## Token Expiration Tracking

### Recommended Tracking Method
1. Create a calendar reminder for token renewal (11 months from creation)
2. Document token creation dates in this file
3. Set up monitoring alerts for authentication failures

### Current Token Status
| Token Type | Last Updated | Next Renewal Due | Status |
|------------|--------------|------------------|---------|
| JFrog API | [Date] | [Date + 1 year] | Active |
| Jira API | [Date] | [Date + 1 year] | Active |
| Confluence API | [Date] | [Date + 1 year] | Active |

## Emergency Procedures

### If Tokens Expire Unexpectedly
1. **Immediate Action**: Generate new tokens using the processes above
2. **Update Environment**: Modify `.env` file with new tokens
3. **Restart Services**: Restart all application services
4. **Verify Functionality**: Run health checks and test integrations
5. **Document Incident**: Update this file with the incident details

### Backup Token Strategy
- Consider creating backup tokens before expiration
- Store backup tokens securely (not in version control)
- Test backup tokens before primary token expiration

## Contact Information

For token-related issues or questions:
- **JFrog Issues**: Contact MicroStrategy IT support
- **Atlassian Issues**: Contact Atlassian administrator
- **Application Issues**: Contact development team

---

**Last Updated**: [Current Date]
**Next Review**: [Date + 6 months]

# AWS SSO Login Automation

Automate AWS SSO login across multiple accounts and roles. This tool simplifies the process of authenticating with AWS SSO and obtaining temporary credentials for multiple AWS accounts.

## Features

- 🔐 Automated AWS SSO authentication with browser-based login
- 🔄 Login to multiple AWS accounts simultaneously
- 📝 Save credentials to AWS CLI profiles
- 🎯 Interactive mode to select accounts and roles
- 🐳 Docker support for containerized execution
- ⏰ Automatic credential expiration tracking

## Prerequisites

- AWS SSO configured in your organization
- Docker (for containerized usage) OR Python 3.11+ (for local usage)
- Access to AWS SSO portal URL

## Quick Start

### 1. Configuration

Create a `config.json` file from the example:

```bash
cp config.json.example config.json
```

Edit `config.json` with your AWS SSO details:

```json
{
  "sso_start_url": "https://your-sso-portal.awsapps.com/start",
  "sso_region": "us-east-1",
  "accounts": [
    {
      "account_id": "123456789012",
      "role_name": "AdministratorAccess",
      "profile_name": "production-admin"
    },
    {
      "account_id": "123456789013",
      "role_name": "ReadOnlyAccess",
      "profile_name": "staging-readonly"
    }
  ]
}
```

**Configuration Fields:**
- `sso_start_url`: Your AWS SSO portal URL
- `sso_region`: AWS region where SSO is configured (e.g., us-east-1)
- `accounts`: List of accounts to login to
  - `account_id`: AWS account ID
  - `role_name`: IAM role name to assume
  - `profile_name`: Local AWS CLI profile name

### 2. Running with Docker (Recommended)

#### Build the Docker image

```bash
docker build -t aws-sso-login .
```

#### Run with config file

```bash
docker run -it --rm \
  -v $(pwd)/config.json:/app/config.json \
  -v ~/.aws:/root/.aws \
  aws-sso-login
```

#### Interactive mode (select accounts/roles manually)

```bash
docker run -it --rm \
  -v $(pwd)/config.json:/app/config.json \
  -v ~/.aws:/root/.aws \
  aws-sso-login --interactive
```

### 3. Running Locally (Without Docker)

#### Install dependencies

```bash
pip install -r requirements.txt
```

#### Run the script

```bash
# Login using config.json
python sso_login.py

# Interactive mode
python sso_login.py --interactive

# Use custom config file
python sso_login.py --config my-config.json
```

## Usage Examples

### Example 1: Automated Login (Using config.json)

```bash
docker run -it --rm \
  -v $(pwd)/config.json:/app/config.json \
  -v ~/.aws:/root/.aws \
  aws-sso-login
```

This will:
1. Open your browser to AWS SSO login page
2. Wait for you to authenticate
3. Automatically login to all accounts configured in `config.json`
4. Save credentials to `~/.aws/credentials`

### Example 2: Interactive Login

```bash
docker run -it --rm \
  -v $(pwd)/config.json:/app/config.json \
  -v ~/.aws:/root/.aws \
  aws-sso-login --interactive
```

This will:
1. Authenticate with AWS SSO
2. List all available accounts
3. Let you select which accounts to login to
4. Let you select which roles to use
5. Save credentials to profiles

### Example 3: Using the Credentials

After running the tool, use the configured profiles:

```bash
# List S3 buckets in production account
aws --profile production-admin s3 ls

# Describe EC2 instances in staging account
aws --profile staging-readonly ec2 describe-instances

# Set default profile
export AWS_PROFILE=production-admin
aws s3 ls
```

## Docker Compose (Optional)

Create a `docker-compose.yml` for easier execution:

```yaml
version: '3.8'

services:
  aws-sso-login:
    build: .
    container_name: aws-sso-login
    volumes:
      - ./config.json:/app/config.json
      - ~/.aws:/root/.aws
    stdin_open: true
    tty: true
```

Run with:

```bash
docker-compose run --rm aws-sso-login
```

## Credential Expiration

- Credentials are temporary and typically expire after 1-12 hours (depending on your AWS SSO configuration)
- The tool tracks expiration times and adds them as comments in the credentials file
- Run the tool again when credentials expire

## Troubleshooting

### Browser doesn't open automatically

If the browser doesn't open automatically, copy the verification URL from the terminal and paste it into your browser manually.

### "Configuration file not found" error

Make sure you've created `config.json` from `config.json.example` and mounted it correctly in Docker.

### "No accounts configured" warning

Either:
- Add accounts to `config.json`, or
- Use `--interactive` flag to select accounts manually

### Permission denied on ~/.aws

Make sure the `~/.aws` directory exists and has proper permissions:

```bash
mkdir -p ~/.aws
chmod 700 ~/.aws
```

### Credentials not working

- Check if credentials have expired (look at expiration time in credentials file)
- Verify you're using the correct profile name
- Re-run the login tool to refresh credentials

## How It Works

1. **Authentication**: Uses AWS SSO OIDC device authorization flow
2. **Browser Login**: Opens your browser to authenticate with your identity provider
3. **Token Exchange**: Exchanges device code for access token
4. **Account Access**: Lists available accounts and roles
5. **Credential Generation**: Obtains temporary credentials for each account/role
6. **Profile Creation**: Writes credentials to `~/.aws/credentials` as named profiles

## Security Considerations

- Never commit `config.json` with real account IDs to version control
- Credentials are temporary and automatically expire
- The tool uses official AWS SDK (boto3) for all operations
- Access tokens are not persisted to disk
- Docker container runs with minimal privileges

## Advanced Configuration

### Using Environment Variables

You can override config values with environment variables:

```bash
docker run -it --rm \
  -e SSO_START_URL=https://your-portal.awsapps.com/start \
  -e SSO_REGION=us-west-2 \
  -v ~/.aws:/root/.aws \
  aws-sso-login --interactive
```

### Custom AWS Directory

Mount a different AWS directory:

```bash
docker run -it --rm \
  -v $(pwd)/config.json:/app/config.json \
  -v /custom/path:/root/.aws \
  aws-sso-login
```

## Contributing

Contributions are welcome! Please feel free to submit issues or pull requests.

## License

MIT License - See LICENSE file for details

## Support

For issues and questions:
- Check the Troubleshooting section above
- Review AWS SSO documentation
- Open an issue on the repository

## Related Tools

- [AWS CLI](https://aws.amazon.com/cli/) - Official AWS command line tool
- [aws-vault](https://github.com/99designs/aws-vault) - Secure credential storage
- [granted](https://github.com/common-fate/granted) - Terminal-based AWS SSO access

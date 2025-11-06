#!/usr/bin/env python3
"""
AWS SSO Login Automation Tool
Automates AWS SSO login across multiple accounts and roles
"""

import json
import os
import sys
import time
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import boto3
from botocore.exceptions import ClientError


class AWSSSOLogin:
    def __init__(self, config_path: str = "config.json"):
        """Initialize AWS SSO Login with configuration"""
        self.config_path = config_path
        self.config = self._load_config()
        self.sso_client = None
        self.sso_oidc_client = None
        self.access_token = None

    def _load_config(self) -> Dict:
        """Load configuration from JSON file"""
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            print(f"✓ Loaded configuration from {self.config_path}")
            return config
        except FileNotFoundError:
            print(f"✗ Configuration file not found: {self.config_path}")
            print("Please create a config.json file. See config.json.example for reference.")
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"✗ Invalid JSON in configuration file: {e}")
            sys.exit(1)

    def _get_aws_credentials_path(self) -> Path:
        """Get the AWS credentials file path"""
        return Path.home() / '.aws' / 'credentials'

    def _get_aws_config_path(self) -> Path:
        """Get the AWS config file path"""
        return Path.home() / '.aws' / 'config'

    def authenticate_sso(self) -> str:
        """Authenticate with AWS SSO and return access token"""
        sso_region = self.config.get('sso_region', 'us-east-1')
        start_url = self.config.get('sso_start_url')

        if not start_url:
            print("✗ sso_start_url not found in configuration")
            sys.exit(1)

        print(f"\n🔐 Authenticating with AWS SSO...")
        print(f"Start URL: {start_url}")
        print(f"Region: {sso_region}")

        # Initialize clients
        self.sso_oidc_client = boto3.client('sso-oidc', region_name=sso_region)
        self.sso_client = boto3.client('sso', region_name=sso_region)

        try:
            # Register the client
            client_creds = self.sso_oidc_client.register_client(
                clientName='aws-sso-login-automation',
                clientType='public'
            )

            client_id = client_creds['clientId']
            client_secret = client_creds['clientSecret']

            # Start device authorization
            device_auth = self.sso_oidc_client.start_device_authorization(
                clientId=client_id,
                clientSecret=client_secret,
                startUrl=start_url
            )

            device_code = device_auth['deviceCode']
            user_code = device_auth['userCode']
            verification_uri = device_auth['verificationUriComplete']
            expires_in = device_auth['expiresIn']

            print(f"\n📋 Verification Code: {user_code}")
            print(f"🌐 Opening browser to: {verification_uri}")
            print(f"⏰ Code expires in {expires_in} seconds")

            # Open browser automatically
            try:
                webbrowser.open(verification_uri)
                print("✓ Browser opened automatically")
            except Exception:
                print("⚠ Could not open browser automatically. Please open the URL manually.")

            print("\n⏳ Waiting for authorization...")

            # Poll for token
            interval = device_auth.get('interval', 5)
            timeout = time.time() + expires_in

            while time.time() < timeout:
                try:
                    token_response = self.sso_oidc_client.create_token(
                        clientId=client_id,
                        clientSecret=client_secret,
                        grantType='urn:ietf:params:oauth:grant-type:device_code',
                        deviceCode=device_code
                    )

                    self.access_token = token_response['accessToken']
                    print("✓ Successfully authenticated with AWS SSO!\n")
                    return self.access_token

                except self.sso_oidc_client.exceptions.AuthorizationPendingException:
                    time.sleep(interval)
                except self.sso_oidc_client.exceptions.SlowDownException:
                    interval += 5
                    time.sleep(interval)

            print("✗ Authentication timeout. Please try again.")
            sys.exit(1)

        except ClientError as e:
            print(f"✗ Error during authentication: {e}")
            sys.exit(1)

    def list_accounts(self) -> List[Dict]:
        """List all available AWS accounts"""
        if not self.access_token:
            self.authenticate_sso()

        try:
            accounts = []
            paginator = self.sso_client.get_paginator('list_accounts')

            for page in paginator.paginate(accessToken=self.access_token):
                accounts.extend(page['accountList'])

            return accounts
        except ClientError as e:
            print(f"✗ Error listing accounts: {e}")
            return []

    def list_account_roles(self, account_id: str) -> List[Dict]:
        """List available roles for an account"""
        if not self.access_token:
            self.authenticate_sso()

        try:
            roles = []
            paginator = self.sso_client.get_paginator('list_account_roles')

            for page in paginator.paginate(
                accessToken=self.access_token,
                accountId=account_id
            ):
                roles.extend(page['roleList'])

            return roles
        except ClientError as e:
            print(f"✗ Error listing roles for account {account_id}: {e}")
            return []

    def get_role_credentials(self, account_id: str, role_name: str) -> Optional[Dict]:
        """Get temporary credentials for a specific account and role"""
        if not self.access_token:
            self.authenticate_sso()

        try:
            response = self.sso_client.get_role_credentials(
                accessToken=self.access_token,
                accountId=account_id,
                roleName=role_name
            )

            return response['roleCredentials']
        except ClientError as e:
            print(f"✗ Error getting credentials for {account_id}/{role_name}: {e}")
            return None

    def write_credentials_to_profile(self, profile_name: str, credentials: Dict, account_id: str, role_name: str):
        """Write credentials to AWS credentials file"""
        aws_dir = Path.home() / '.aws'
        aws_dir.mkdir(exist_ok=True)

        credentials_file = aws_dir / 'credentials'

        # Read existing credentials
        existing_content = {}
        if credentials_file.exists():
            with open(credentials_file, 'r') as f:
                current_section = None
                for line in f:
                    line = line.strip()
                    if line.startswith('[') and line.endswith(']'):
                        current_section = line[1:-1]
                        existing_content[current_section] = []
                    elif current_section and line:
                        existing_content[current_section].append(line)

        # Update or add the profile
        expiration = datetime.fromtimestamp(credentials['expiration'] / 1000)
        existing_content[profile_name] = [
            f"aws_access_key_id = {credentials['accessKeyId']}",
            f"aws_secret_access_key = {credentials['secretAccessKey']}",
            f"aws_session_token = {credentials['sessionToken']}",
            f"# Expires: {expiration.isoformat()}",
            f"# Account: {account_id}",
            f"# Role: {role_name}"
        ]

        # Write back to file
        with open(credentials_file, 'w') as f:
            for profile, lines in existing_content.items():
                f.write(f"[{profile}]\n")
                for line in lines:
                    f.write(f"{line}\n")
                f.write("\n")

        print(f"✓ Credentials written to profile: {profile_name}")
        print(f"  Expires: {expiration.strftime('%Y-%m-%d %H:%M:%S')}")

    def login_to_accounts(self, account_configs: Optional[List[Dict]] = None):
        """Login to configured accounts"""
        if not self.access_token:
            self.authenticate_sso()

        # Use account configs from config file if not provided
        if account_configs is None:
            account_configs = self.config.get('accounts', [])

        if not account_configs:
            print("⚠ No accounts configured. Listing all available accounts...")
            self.interactive_login()
            return

        print(f"\n🔄 Logging in to {len(account_configs)} account(s)...\n")

        success_count = 0
        for account_config in account_configs:
            account_id = account_config.get('account_id')
            role_name = account_config.get('role_name')
            profile_name = account_config.get('profile_name', f"{account_id}-{role_name}")

            if not account_id or not role_name:
                print(f"⚠ Skipping invalid account config: {account_config}")
                continue

            print(f"📍 Processing: {profile_name}")
            print(f"   Account: {account_id}")
            print(f"   Role: {role_name}")

            credentials = self.get_role_credentials(account_id, role_name)
            if credentials:
                self.write_credentials_to_profile(profile_name, credentials, account_id, role_name)
                success_count += 1

            print()

        print(f"✅ Successfully logged in to {success_count}/{len(account_configs)} account(s)")
        print(f"\n💡 Use profiles with: aws --profile <profile_name> <command>")

    def interactive_login(self):
        """Interactive mode to select and login to accounts"""
        if not self.access_token:
            self.authenticate_sso()

        # List all accounts
        print("\n📋 Fetching available accounts...\n")
        accounts = self.list_accounts()

        if not accounts:
            print("✗ No accounts found")
            return

        print("Available Accounts:")
        print("-" * 80)
        for idx, account in enumerate(accounts, 1):
            print(f"{idx}. {account['accountName']} ({account['accountId']}) - {account['emailAddress']}")

        print("\n💡 Enter account numbers separated by commas (e.g., 1,3,5) or 'all' for all accounts:")
        selection = input("Selection: ").strip().lower()

        if selection == 'all':
            selected_accounts = accounts
        else:
            try:
                indices = [int(x.strip()) - 1 for x in selection.split(',')]
                selected_accounts = [accounts[i] for i in indices if 0 <= i < len(accounts)]
            except (ValueError, IndexError):
                print("✗ Invalid selection")
                return

        # For each selected account, get roles
        account_configs = []
        for account in selected_accounts:
            account_id = account['accountId']
            account_name = account['accountName']

            print(f"\n📋 Fetching roles for {account_name} ({account_id})...")
            roles = self.list_account_roles(account_id)

            if not roles:
                print(f"⚠ No roles found for account {account_id}")
                continue

            if len(roles) == 1:
                # Auto-select if only one role
                role = roles[0]
                profile_name = f"{account_name}-{role['roleName']}"
                account_configs.append({
                    'account_id': account_id,
                    'role_name': role['roleName'],
                    'profile_name': profile_name
                })
                print(f"✓ Auto-selected role: {role['roleName']}")
            else:
                print(f"Available roles for {account_name}:")
                for idx, role in enumerate(roles, 1):
                    print(f"  {idx}. {role['roleName']}")

                role_selection = input(f"Select role (1-{len(roles)}): ").strip()
                try:
                    role_idx = int(role_selection) - 1
                    if 0 <= role_idx < len(roles):
                        role = roles[role_idx]
                        profile_name = f"{account_name}-{role['roleName']}"
                        account_configs.append({
                            'account_id': account_id,
                            'role_name': role['roleName'],
                            'profile_name': profile_name
                        })
                    else:
                        print(f"⚠ Invalid selection for {account_name}, skipping")
                except ValueError:
                    print(f"⚠ Invalid input for {account_name}, skipping")

        # Login to selected accounts
        if account_configs:
            self.login_to_accounts(account_configs)
        else:
            print("\n⚠ No valid accounts/roles selected")


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description='AWS SSO Login Automation Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Login using config.json
  python sso_login.py

  # Use custom config file
  python sso_login.py --config my-config.json

  # Interactive mode (select accounts/roles)
  python sso_login.py --interactive
        """
    )

    parser.add_argument(
        '--config',
        default='config.json',
        help='Path to configuration file (default: config.json)'
    )

    parser.add_argument(
        '--interactive', '-i',
        action='store_true',
        help='Interactive mode to select accounts and roles'
    )

    args = parser.parse_args()

    print("=" * 80)
    print("AWS SSO Login Automation Tool")
    print("=" * 80)

    sso_login = AWSSSOLogin(config_path=args.config)

    if args.interactive:
        sso_login.interactive_login()
    else:
        sso_login.login_to_accounts()

    print("\n" + "=" * 80)
    print("✅ Done!")
    print("=" * 80)


if __name__ == '__main__':
    main()

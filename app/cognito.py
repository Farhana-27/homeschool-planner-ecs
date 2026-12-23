"""Everything that talks to Amazon Cognito."""
import base64
import json
import os
import secrets
from functools import lru_cache

import boto3
from botocore import UNSIGNED
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

# Any Cognito call can fail with one of these
ERRORS = (BotoCoreError, ClientError)
WRONG_CODE = {"CodeMismatchException"}
EXPIRED_CODE = {"ExpiredCodeException", "NotAuthorizedException"}


@lru_cache
def public_client():
    # Logging in needs no AWS permissions, so these calls are not signed
    return boto3.client(
        "cognito-idp",
        region_name=os.environ.get("AWS_REGION", "eu-west-2"),
        config=Config(signature_version=UNSIGNED),
    )


@lru_cache
def admin_client():
    # Adding and removing people does. In ECS the permissions come from the task role
    return boto3.client("cognito-idp", region_name=os.environ.get("AWS_REGION", "eu-west-2"))


def error_code(error):
    return getattr(error, "response", {}).get("Error", {}).get("Code", type(error).__name__)


def send_code(email):
    """Email a login code. Returns the session needed to check it."""
    response = public_client().initiate_auth(
        ClientId=os.environ["COGNITO_CLIENT_ID"],
        AuthFlow="USER_AUTH",
        AuthParameters={"USERNAME": email, "PREFERRED_CHALLENGE": "EMAIL_OTP"},
    )
    if response.get("ChallengeName") != "EMAIL_OTP":
        raise RuntimeError(f"Expected EMAIL_OTP, got {response.get('ChallengeName')}")
    return response["Session"]


def check_code(email, session, code):
    """Check a login code. Returns Cognito's ID for the user, or raises if it is wrong."""
    response = public_client().respond_to_auth_challenge(
        ClientId=os.environ["COGNITO_CLIENT_ID"],
        ChallengeName="EMAIL_OTP",
        Session=session,
        ChallengeResponses={"USERNAME": email, "EMAIL_OTP_CODE": code},
    )
    result = response.get("AuthenticationResult")
    if not result:
        raise RuntimeError(f"Login not finished, got {response.get('ChallengeName')}")
    # The token came straight from Cognito over HTTPS, so its signature needs no checking
    payload = result["IdToken"].split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))["sub"]


def add_user(email):
    pool = os.environ["COGNITO_USER_POOL_ID"]
    try:
        admin_client().admin_create_user(
            UserPoolId=pool,
            Username=email,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "email_verified", "Value": "true"},
            ],
            MessageAction="SUPPRESS",
        )
    except ClientError as error:
        if error_code(error) != "UsernameExistsException":
            raise
    # Activates the account. Nobody sees this password, and password login is turned off
    admin_client().admin_set_user_password(
        UserPoolId=pool,
        Username=email,
        Password=secrets.token_urlsafe(32) + "aA1-",
        Permanent=True,
    )


def remove_user(email):
    try:
        admin_client().admin_delete_user(
            UserPoolId=os.environ["COGNITO_USER_POOL_ID"], Username=email
        )
    except ClientError as error:
        if error_code(error) != "UserNotFoundException":
            raise

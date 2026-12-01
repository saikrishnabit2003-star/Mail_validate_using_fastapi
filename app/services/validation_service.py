from app.core.validator_core import EmailValidator

class ValidationService:

    def __init__(self):
        self.validator = EmailValidator()

    def validate_email(self, email: str):
        return self.validator.validate(email)

    def check_network_health(self):
        return self.validator.check_network_health()
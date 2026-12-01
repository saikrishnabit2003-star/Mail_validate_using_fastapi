from app.core.validator_core import EmailValidator

validator = EmailValidator()

result = validator.validate("saikrishnabit2003@gmail.com")

print(result)
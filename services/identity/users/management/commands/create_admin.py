import getpass

from django.core.management.base import BaseCommand, CommandError

from users.models import User
from users.serializers import check_password_strength


class Command(BaseCommand):
    help = "Create a staff login. They have to turn on MFA before the admin pages open."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, email, **options):
        if User.objects.filter(email=email.lower()).exists():
            raise CommandError("There is already a user with this email.")
        password = getpass.getpass("Password: ")
        check_password_strength(password, User(email=email), "password")
        User.objects.create_user(email, password, role=User.Role.ADMIN)
        self.stdout.write("Created. Log in and turn on two-step login to use the admin pages.")

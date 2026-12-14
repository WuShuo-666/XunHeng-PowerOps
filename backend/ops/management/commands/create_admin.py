import getpass
import os
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError
from ops.models import User


class Command(BaseCommand):
    help = 'Create a business administrator without enabling a Django superuser.'
    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)
        parser.add_argument('--name', required=True)
    def handle(self, *args, **options):
        if User.objects.filter(username=options['username']).exists():
            raise CommandError('账号已存在，未覆盖')
        password = os.getenv('POWER_ADMIN_PASSWORD') or getpass.getpass('新管理员密码：')
        user = User(username=options['username'], display_name=options['name'], role='admin')
        validate_password(password, user)
        user.set_password(password)
        user.save()
        self.stdout.write('业务管理员已创建，未授予自动业务审批或超级用户权限。')

from django.core.management.base import BaseCommand
from rest_framework.exceptions import ValidationError
from ops.models import InspectionPlan
from ops.services import generate_plan, audit


class Command(BaseCommand):
    help = 'Idempotently generate due tasks from active inspection plans.'
    def handle(self, *args, **options):
        total, skipped = 0, 0
        for plan in InspectionPlan.objects.filter(is_active=True, device__is_active=True).order_by('id'):
            try:
                count = generate_plan(plan)
            except ValidationError:
                # A revoked or disabled assignee must not stop every other valid plan.
                skipped += 1
                self.stderr.write(f'Plan {plan.pk} skipped: review device and assignee authorization')
                continue
            if count:
                audit(plan.created_by, '周期计划自动生成任务', plan, {'created': count, 'trigger': 'scheduler'})
            total += count
        self.stdout.write(f'Generated {total} due tasks; skipped {skipped} invalid plans')

from django.core.management.base import BaseCommand

from shop.models import Category


class Command(BaseCommand):
    help = "Create the default product categories."

    def handle(self, *args, **options):
        for name in ["Home", "Electronics", "Fashion", "Grocery"]:
            Category.objects.get_or_create(name=name)
        self.stdout.write(self.style.SUCCESS("Categories ready."))

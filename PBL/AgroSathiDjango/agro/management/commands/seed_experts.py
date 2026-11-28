from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from agro.models import ExpertProfile


class Command(BaseCommand):
    help = "Seeds the database with placeholder expert profiles for the Consultation feature."

    def handle(self, *args, **kwargs):
        experts_data = [
            {
                "username": "expert_ramesh",
                "first_name": "Ramesh",
                "last_name": "Patil",
                "specialization": "Agronomy Specialist",
                "rating": 4.8,
            },
            {
                "username": "expert_sunita",
                "first_name": "Sunita",
                "last_name": "Deshmukh",
                "specialization": "Plant Pathologist",
                "rating": 4.9,
            },
            {
                "username": "expert_vijay",
                "first_name": "Vijay",
                "last_name": "Kulkarni",
                "specialization": "Soil Scientist",
                "rating": 4.7,
            },
            {
                "username": "expert_amit",
                "first_name": "Amit",
                "last_name": "Singh",
                "specialization": "Horticulture Expert",
                "rating": 4.6,
            },
            {
                "username": "expert_priya",
                "first_name": "Priya",
                "last_name": "Sharma",
                "specialization": "Crop Protection",
                "rating": 4.8,
            },
        ]

        created_count = 0
        for data in experts_data:
            user, created = User.objects.get_or_create(
                username=data["username"],
                defaults={
                    "first_name": data["first_name"],
                    "last_name": data["last_name"],
                    "email": f"{data['username']}@example.com",
                },
            )
            if created:
                user.set_password("testpass123")
                user.save()

            profile, profile_created = ExpertProfile.objects.get_or_create(
                user=user,
                defaults={
                    "specialization": data["specialization"],
                    "rating": data["rating"],
                },
            )
            if profile_created:
                created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded {created_count} experts. Password is testpass123"
            )
        )

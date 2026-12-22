#!/usr/bin/env python3
"""
Setup script for Stripe billing integration.

This script initializes the billing system:
1. Seeds default billing plans into the database
2. Validates Stripe API configuration
3. Tests webhook endpoint

Usage:
    python scripts/setup_billing.py --seed-plans
    python scripts/setup_billing.py --validate-stripe
    python scripts/setup_billing.py --all
"""

import asyncio
import argparse
import sys
import logging
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent
sys.path.insert(0, str(backend_path))

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings
from app.core.database import Base
from app.services.billing_service import billing_service

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


async def seed_billing_plans():
    """Seed default billing plans into database."""
    print("Seeding billing plans...")

    engine = create_async_engine(settings.DATABASE_URL)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with async_session() as db:
            await billing_service.seed_plans(db)
        print("✓ Billing plans seeded successfully")
        return True
    except Exception as e:
        print(f"✗ Error seeding plans: {str(e)}")
        return False
    finally:
        await engine.dispose()


def validate_stripe_config():
    """Validate Stripe API configuration."""
    print("Validating Stripe configuration...")

    errors = []

    if not settings.STRIPE_SECRET_KEY:
        errors.append("STRIPE_SECRET_KEY not configured")
    elif not settings.STRIPE_SECRET_KEY.startswith("sk_"):
        errors.append("STRIPE_SECRET_KEY doesn't look valid (should start with sk_)")
    else:
        print("  ✓ STRIPE_SECRET_KEY configured")

    if not settings.STRIPE_PUBLISHABLE_KEY:
        errors.append("STRIPE_PUBLISHABLE_KEY not configured")
    elif not settings.STRIPE_PUBLISHABLE_KEY.startswith("pk_"):
        errors.append("STRIPE_PUBLISHABLE_KEY doesn't look valid (should start with pk_)")
    else:
        print("  ✓ STRIPE_PUBLISHABLE_KEY configured")

    if not settings.STRIPE_WEBHOOK_SECRET:
        errors.append("STRIPE_WEBHOOK_SECRET not configured")
    elif not settings.STRIPE_WEBHOOK_SECRET.startswith("whsec_"):
        errors.append("STRIPE_WEBHOOK_SECRET doesn't look valid (should start with whsec_)")
    else:
        print("  ✓ STRIPE_WEBHOOK_SECRET configured")

    if errors:
        print("\n✗ Configuration errors:")
        for error in errors:
            print(f"  - {error}")
        return False

    # Try to validate with Stripe API
    try:
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY
        # Just verify we can call the API
        _ = stripe.Account.retrieve()
        print("  ✓ Stripe API connection verified")
        return True
    except Exception as e:
        print(f"✗ Stripe API error: {str(e)}")
        return False


def test_webhook_endpoint():
    """Print webhook endpoint configuration."""
    print("Webhook endpoint configuration:")
    print(f"  URL: {settings.CORS_ORIGINS}/api/v1/billing/webhook/stripe")
    print(f"  Method: POST")
    print(f"  Authentication: Stripe signature verification (whsec_*)")
    print("\nWebhook events to configure in Stripe Dashboard:")
    print("  - checkout.session.completed")
    print("  - invoice.payment_succeeded")
    print("  - invoice.payment_failed")
    print("  - customer.subscription.deleted")
    print("\nThe webhook endpoint will automatically handle all configured events.")
    return True


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Setup Stripe billing integration"
    )
    parser.add_argument(
        "--seed-plans",
        action="store_true",
        help="Seed default billing plans"
    )
    parser.add_argument(
        "--validate-stripe",
        action="store_true",
        help="Validate Stripe API configuration"
    )
    parser.add_argument(
        "--webhook-info",
        action="store_true",
        help="Show webhook endpoint configuration"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all setup tasks"
    )

    args = parser.parse_args()

    if not any([args.seed_plans, args.validate_stripe, args.webhook_info, args.all]):
        parser.print_help()
        return 0

    results = {}

    # Run requested tasks
    if args.all or args.seed_plans:
        results['seed_plans'] = asyncio.run(seed_billing_plans())
        print()

    if args.all or args.validate_stripe:
        results['validate_stripe'] = validate_stripe_config()
        print()

    if args.all or args.webhook_info:
        results['webhook_info'] = test_webhook_endpoint()
        print()

    # Summary
    if results:
        print("Summary:")
        for task, success in results.items():
            status = "✓" if success else "✗"
            task_name = task.replace('_', ' ').title()
            print(f"  {status} {task_name}")

        if all(results.values()):
            print("\n✓ All setup tasks completed successfully!")
            return 0
        else:
            print("\n✗ Some setup tasks failed. Please fix errors above.")
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())

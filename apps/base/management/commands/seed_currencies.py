from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.base.models.currency_models import Currency
from apps.base.models.location_models import Country


class Command(BaseCommand):
    help = "Seed master currencies data"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all existing currencies before seeding",
        )

    def handle(self, *args, **options):
        reset = options.get("reset", False)

        currency_data = [
            {"country": "Afganistan", "name": "Afghani", "symbol": "؋", "code": "AFN", "aliases": ["Afghanistan"]},
            {"country": "Afrika Selatan", "name": "Rand", "symbol": "R", "code": "ZAR", "aliases": ["South Africa"]},
            {"country": "Albania", "name": "Lek", "symbol": "L", "code": "ALL", "aliases": []},
            {"country": "Aljazair", "name": "Dinar Aljazair", "symbol": "د.ج", "code": "DZD", "aliases": ["Algeria"]},
            {"country": "Amerika Serikat", "name": "Dolar AS", "symbol": "$", "code": "USD", "aliases": ["United States", "USA"]},
            {"country": "Angola", "name": "Kwanza", "symbol": "Kz", "code": "AOA", "aliases": []},
            {"country": "Arab Saudi", "name": "Riyal Saudi", "symbol": "﷼", "code": "SAR", "aliases": ["Saudi Arabia"]},
            {"country": "Argentina", "name": "Peso Argentina", "symbol": "$", "code": "ARS", "aliases": []},
            {"country": "Armenia", "name": "Dram Armenia", "symbol": "֏", "code": "AMD", "aliases": []},
            {"country": "Australia", "name": "Dolar Australia", "symbol": "$", "code": "AUD", "aliases": []},
            {"country": "Austria", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": []},
            {"country": "Azerbaijan", "name": "Manat Azerbaijan", "symbol": "₼", "code": "AZN", "aliases": []},
            {"country": "Bangladesh", "name": "Taka", "symbol": "৳", "code": "BDT", "aliases": []},
            {"country": "Belarus", "name": "Rubel Belarus", "symbol": "Br", "code": "BYN", "aliases": []},
            {"country": "Belgia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Belgium"]},
            {"country": "Bolivia", "name": "Boliviano", "symbol": "Bs.", "code": "BOB", "aliases": []},
            {"country": "Brasil", "name": "Real Brasil", "symbol": "R$", "code": "BRL", "aliases": ["Brazil"]},
            {"country": "Brunei", "name": "Dolar Brunei", "symbol": "$", "code": "BND", "aliases": ["Brunei Darussalam"]},
            {"country": "Bulgaria", "name": "Lev Bulgaria", "symbol": "лв", "code": "BGN", "aliases": []},
            {"country": "Kamboja", "name": "Riel", "symbol": "៛", "code": "KHR", "aliases": ["Cambodia"]},
            {"country": "Kanada", "name": "Dolar Kanada", "symbol": "$", "code": "CAD", "aliases": ["Canada"]},
            {"country": "Chile", "name": "Peso Chile", "symbol": "$", "code": "CLP", "aliases": []},
            {"country": "China", "name": "Yuan Renminbi", "symbol": "¥", "code": "CNY", "aliases": ["Tiongkok"]},
            {"country": "Kolombia", "name": "Peso Kolombia", "symbol": "$", "code": "COP", "aliases": ["Colombia"]},
            {"country": "Kroasia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Croatia"]},
            {"country": "Denmark", "name": "Krone Denmark", "symbol": "kr", "code": "DKK", "aliases": []},
            {"country": "Mesir", "name": "Pound Mesir", "symbol": "£", "code": "EGP", "aliases": ["Egypt"]},
            {"country": "Estonia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": []},
            {"country": "Ethiopia", "name": "Birr Ethiopia", "symbol": "Br", "code": "ETB", "aliases": []},
            {"country": "Filipina", "name": "Peso Filipina", "symbol": "₱", "code": "PHP", "aliases": ["Philippines"]},
            {"country": "Finlandia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Finland"]},
            {"country": "Georgia", "name": "Lari", "symbol": "₾", "code": "GEL", "aliases": []},
            {"country": "Jerman", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Germany"]},
            {"country": "Ghana", "name": "Cedi Ghana", "symbol": "₵", "code": "GHS", "aliases": []},
            {"country": "Hong Kong", "name": "Dolar Hong Kong", "symbol": "$", "code": "HKD", "aliases": []},
            {"country": "Hungaria", "name": "Forint", "symbol": "Ft", "code": "HUF", "aliases": ["Hungary"]},
            {"country": "Islandia", "name": "Krona Islandia", "symbol": "kr", "code": "ISK", "aliases": ["Iceland"]},
            {"country": "India", "name": "Rupee India", "symbol": "₹", "code": "INR", "aliases": []},
            {"country": "Indonesia", "name": "Rupiah", "symbol": "Rp", "code": "IDR", "aliases": [], "is_default": True},
            {"country": "Inggris", "name": "Pound Sterling", "symbol": "£", "code": "GBP", "aliases": ["Britania Raya", "United Kingdom"]},
            {"country": "Iran", "name": "Rial Iran", "symbol": "﷼", "code": "IRR", "aliases": []},
            {"country": "Irak", "name": "Dinar Irak", "symbol": "ع.د", "code": "IQD", "aliases": ["Iraq"]},
            {"country": "Irlandia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Ireland"]},
            {"country": "Israel", "name": "Shekel Baru", "symbol": "₪", "code": "ILS", "aliases": []},
            {"country": "Italia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Italy"]},
            {"country": "Jepang", "name": "Yen", "symbol": "¥", "code": "JPY", "aliases": ["Japan"]},
            {"country": "Kazakhstan", "name": "Tenge", "symbol": "₸", "code": "KZT", "aliases": []},
            {"country": "Kenya", "name": "Shilling Kenya", "symbol": "KSh", "code": "KES", "aliases": []},
            {"country": "Korea Selatan", "name": "Won", "symbol": "₩", "code": "KRW", "aliases": ["South Korea", "Korea, Republic of"]},
            {"country": "Kuwait", "name": "Dinar Kuwait", "symbol": "د.ك", "code": "KWD", "aliases": []},
            {"country": "Laos", "name": "Kip", "symbol": "₭", "code": "LAK", "aliases": []},
            {"country": "Latvia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": []},
            {"country": "Lebanon", "name": "Pound Lebanon", "symbol": "ل.ل", "code": "LBP", "aliases": []},
            {"country": "Lithuania", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": []},
            {"country": "Malaysia", "name": "Ringgit", "symbol": "RM", "code": "MYR", "aliases": []},
            {"country": "Meksiko", "name": "Peso Meksiko", "symbol": "$", "code": "MXN", "aliases": ["Mexico"]},
            {"country": "Mongolia", "name": "Tungrik", "symbol": "₮", "code": "MNT", "aliases": []},
            {"country": "Maroko", "name": "Dirham Maroko", "symbol": "د.م.", "code": "MAD", "aliases": ["Morocco"]},
            {"country": "Myanmar", "name": "Kyat", "symbol": "Ks", "code": "MMK", "aliases": ["Burma"]},
            {"country": "Nepal", "name": "Rupee Nepal", "symbol": "Rs", "code": "NPR", "aliases": []},
            {"country": "Netherlands (Belanda)", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Netherlands", "Belanda"]},
            {"country": "New Zeeland (Selandia Baru)", "name": "Dolar Selandia Baru", "symbol": "$", "code": "NZD", "aliases": ["New Zealand", "Selandia Baru"]},
            {"country": "Nigeria", "name": "Naira", "symbol": "₦", "code": "NGN", "aliases": []},
            {"country": "Norwegia", "name": "Krone Norwegia", "symbol": "kr", "code": "NOK", "aliases": ["Norway"]},
            {"country": "Oman", "name": "Rial Oman", "symbol": "﷼", "code": "OMR", "aliases": []},
            {"country": "Pakistan", "name": "Rupee Pakistan", "symbol": "Rs", "code": "PKR", "aliases": []},
            {"country": "Peru", "name": "Sol", "symbol": "S/", "code": "PEN", "aliases": []},
            {"country": "Polandia", "name": "Zloty", "symbol": "zł", "code": "PLN", "aliases": ["Poland"]},
            {"country": "Portugal", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": []},
            {"country": "Prancis", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["France"]},
            {"country": "Qatar", "name": "Riyal Qatar", "symbol": "﷼", "code": "QAR", "aliases": []},
            {"country": "Rumania", "name": "Leu", "symbol": "lei", "code": "RON", "aliases": ["Romania"]},
            {"country": "Rusia", "name": "Rubel", "symbol": "₽", "code": "RUB", "aliases": ["Russian Federation", "Russia"]},
            {"country": "Singapura", "name": "Dolar Singapura", "symbol": "$", "code": "SGD", "aliases": ["Singapore"]},
            {"country": "Slovakia", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": []},
            {"country": "Spanyol", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Spain"]},
            {"country": "Sri Lanka", "name": "Rupee Sri Lanka", "symbol": "Rs", "code": "LKR", "aliases": []},
            {"country": "Swedia", "name": "Korna Swedia", "symbol": "kr", "code": "SEK", "aliases": ["Sweden"]},
            {"country": "Swiss", "name": "Franc Swiss", "symbol": "CHF", "code": "CHF", "aliases": ["Switzerland"]},
            {"country": "Thailand", "name": "Baht", "symbol": "฿", "code": "THB", "aliases": []},
            {"country": "Turki", "name": "Lira", "symbol": "₺", "code": "TRY", "aliases": ["Turkey"]},
            {"country": "Ukraina", "name": "Hryvnia", "symbol": "₴", "code": "UAH", "aliases": ["Ukraine"]},
            {"country": "Uni Emirat Arab", "name": "Dirham", "symbol": "د.إ", "code": "AED", "aliases": ["United Arab Emirates", "UAE"]},
            {"country": "Vietnam", "name": "Dong", "symbol": "₫", "code": "VND", "aliases": ["Viet Nam"]},
            {"country": "Yunani", "name": "Euro", "symbol": "€", "code": "EUR", "aliases": ["Greece"]},
        ]

        def find_country(country_name, aliases):
            search_list = [country_name] + aliases
            for term in search_list:
                clean_term = term.split("(")[0].strip()
                c = Country.objects.filter(name__iexact=term).first()
                if not c:
                    c = Country.objects.filter(name__iexact=clean_term).first()
                if not c:
                    c = Country.objects.filter(name__icontains=clean_term).first()
                if c:
                    return c
            return None

        with transaction.atomic():
            if reset:
                self.stdout.write(self.style.WARNING("Resetting currency data..."))
                Currency.objects.all().delete()

            created_count = 0
            updated_count = 0

            for item in currency_data:
                code = item["code"].upper().strip()
                name = item["name"].strip()
                symbol = item["symbol"].strip()
                country_name_raw = item["country"].strip()
                aliases = item.get("aliases", [])
                is_default = item.get("is_default", False)

                country_obj = find_country(country_name_raw, aliases)
                country_name = country_obj.name if country_obj else country_name_raw

                currency, created = Currency.objects.get_or_create(
                    code=code,
                    defaults={
                        "name": name,
                        "symbol": symbol,
                        "country": country_obj,
                        "country_name": country_name,
                        "is_default": is_default,
                        "exchange_rate": Decimal("1.000000") if is_default else Decimal("1.000000"),
                        "status": 1,
                    },
                )

                if created:
                    created_count += 1
                    self.stdout.write(self.style.SUCCESS(f"[CREATED] {code} - {name} ({symbol}) - {country_name}"))
                else:
                    updated = False
                    if not currency.country and country_obj:
                        currency.country = country_obj
                        updated = True
                    if not currency.country_name:
                        currency.country_name = country_name
                        updated = True
                    if not currency.symbol and symbol:
                        currency.symbol = symbol
                        updated = True
                    if is_default and not currency.is_default:
                        currency.is_default = True
                        updated = True
                    if updated:
                        currency.save()
                        updated_count += 1
                        self.stdout.write(self.style.SUCCESS(f"[UPDATED] {code} - {name}"))
                    else:
                        self.stdout.write(f"[SKIPPED] {code} already exists.")

        self.stdout.write(
            self.style.SUCCESS(
                f"\nSeeding completed: {created_count} created, {updated_count} updated, {Currency.objects.count()} total currencies in database."
            )
        )

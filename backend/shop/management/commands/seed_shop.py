"""
Seed the shop with realistic Persian cosmetics demo data.

Why this command is written the way it is (Task 14.4.1.3, ADR 0002):

* It NEVER passes ``slug=`` anywhere. Every Category/Brand/Product slug is
  produced by the model's own ``save()`` (``persian_slugify`` + collision
  loop), so running this command is an end-to-end exercise of the real code
  path, not of ``persian_slugify`` in isolation. (An earlier version computed
  slugs itself in ``get_or_create(defaults={"slug": ...})``, which bypassed
  ``save()`` and so could never have caught a regression in it.)
* Lookups use the NORMALISED name, but creation passes the RAW name. Stored
  names have ZWNJ stripped by ``normalize_persian_text``, so looking a row up by
  its raw name would never match on a re-run (duplicates), while creating from
  the normalised name would throw away the ZWNJ that ``persian_slugify`` needs as
  a word boundary ("قاب~گوشی" -> "mrtub-knnde", not "mrtubknnde").
* It verifies its own result and fails loudly if any slug is empty/malformed.
* Output is deterministic (fixed RNG seed), so tests can pin exact slugs.

Notation: in the data below ``~`` stands for ZWNJ (U+200C), which is invisible
in an editor; it is converted by ``z()`` before use.
"""

import random
import re

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.money import to_whole_toman_rial
from shop.models import (
    Brand,
    Category,
    Color,
    Product,
    ProductColor,
    ProductVariant,
    Review,
)
from shop.text_utils import normalize_persian_text

ZWNJ = "\u200c"
VALID_SLUG = re.compile(r"^[a-z0-9_]+(-[a-z0-9_]+)*$")
RNG_SEED = 14_4_1_3


def z(text):
    """Seed-data notation: '~' -> ZWNJ."""
    return text.replace("~", ZWNJ)


# (parent, [sub-categories])
CATEGORIES = [
    (
        "قاب و محافظت گوشی",
        [
            "قاب و کاور گوشی",
            "قاب~گوشی",
            "شارژر و آداپتور",
            "محافظ صفحه نمایش",
            "هولدر و پایه نگهدارنده",
        ],
    ),
    ("لوازم شارژ و اتصال", ["کابل شارژ", "هندزفری و هدفون", "پاوربانک", "مبدل و تبدیل‌کننده"]),
    ("ذخیره‌سازی و صوت", ["اسپیکر و هدفون", "کارت حافظه و فلش", "لوازم جانبی و قطعات"]),
    ("قاب و کاور", ["قاب گوشی", "قاب تبلت"]),
    ("محافظت و نگهداری", ["محافظ لنز و بدنه", "پایه و نگهدارنده"]),
]

# (name, country of origin). Mix of Persian-script and Latin brand names, as
# Persian shops list both.
BRANDS = [
    ("انکر", "چین"),
    ("بیسوس", "چین"),
    ("یوسمز", "چین"),
    ("مک‌دودو", "چین"),
    ("شیائومی", "چین"),
    ("سامسونگ", "چین"),
    ("اپل", "چین"),
    ("یوگرین", "چین"),
    ("گرین لاین", "چین"),
    ("روموس", "چین"),
    ("هویت", "چین"),
    ("The Ordinary", "کانادا"),
    ("Dr. Jart+", "کره جنوبی"),
]

COLORS = [
    ("مشکی", "#111111"),
    ("سرمه‌ای", "#5D4037"),
    ("صورتی", "#E8A0B4"),
    ("قرمز", "#C0262B"),
    ("طلایی", "#B76E79"),
    ("نارنجی", "#F2785C"),
    ("بنفش", "#7B1F3A"),
    ("سفید", "#EBD3B7"),
    ("نقره‌ای", "#E2C3A0"),
    ("خاکستری", "#C49A6C"),
]

# price: Toman (whole). discount: percent or None. variants: list of dicts with
# optional volume (ml) / color / extra (Toman added to the base price).
PRODUCTS = [
    # ── قاب و محافظت گوشی ───────────────────────────────────────────────
    {
        "name": "کابل شارژ سریع USB-C به USB-C یک متری",
        "category": "شارژر و آداپتور",
        "brand": "انکر",
        "price": 1_250_000,
        "discount": 20,
        "skin": "all",
        "vegan": True,
        "variants": [{"volume": 30}],
    },
    {
        "name": "پاوربانک ۲۰۰۰۰ میلی‌آمپر ساعت فست شارژ",
        "category": "شارژر و آداپتور",
        "brand": "سامسونگ",
        "price": 890_000,
        "skin": "dry",
        "variants": [{"volume": 30}, {"volume": 60, "extra": 520_000}],
    },
    {
        "name": "شارژر دیواری ۳۰ وات USB-C",
        "category": "شارژر و آداپتور",
        "brand": "یوگرین",
        "price": 1_480_000,
        "skin": "all",
        "variants": [{"volume": 30}],
    },
    {
        "name": "The Ordinary Niacinamide 10% + Zinc 1%",
        "category": "شارژر و آداپتور",
        "brand": "The Ordinary",
        "price": 760_000,
        "skin": "oily",
        "vegan": True,
        "cruelty_free": True,
        "variants": [{"volume": 30}],
    },
    {
        "name": "قاب سیلیکونی محافظ گوشی",
        "category": "قاب~گوشی",
        "brand": "بیسوس",
        "price": 389_000,
        "skin": "dry",
        "variants": [{"volume": 50}, {"volume": 100, "extra": 220_000}],
    },
    {
        # Same name as the previous one, different brand: exercises the
        # "-1" collision suffix through the real seeding path.
        "name": "قاب سیلیکونی محافظ گوشی",
        "category": "قاب~گوشی",
        "brand": "گرین لاین",
        "price": 640_000,
        "skin": "dry",
        "variants": [{"volume": 50}],
    },
    {
        "name": "گلس تمام‌صفحه ضدخش گوشی",
        "category": "قاب و کاور گوشی",
        "brand": "روموس",
        "price": 520_000,
        "discount": 10,
        "skin": "oily",
        "variants": [{"volume": 236}],
    },
    {
        "name": "محافظ صفحه نمایش شفاف ضدخش",
        "category": "محافظ صفحه نمایش",
        "brand": "یوگرین",
        "price": 495_000,
        "skin": "oily",
        "spf": 50,
        "variants": [{"volume": 50}, {"volume": 75, "extra": 150_000}],
    },
    {
        # Same name again (second brand) -> "-1".
        "name": "محافظ صفحه نمایش شفاف ضدخش",
        "category": "محافظ صفحه نمایش",
        "brand": "اپل",
        "price": 430_000,
        "discount": 15,
        "skin": "oily",
        "spf": 50,
        "variants": [{"volume": 50}],
    },
    {
        "name": "محافظ صفحه نمایش مات ضدبازتاب",
        "category": "محافظ صفحه نمایش",
        "brand": "مک‌دودو",
        "price": 575_000,
        "skin": "combination",
        "spf": 30,
        "variants": [
            {"color": "سفید", "volume": 40},
            {"color": "نقره‌ای", "volume": 40},
        ],
    },
    {
        "name": "هولدر رومیزی تاشو موبایل",
        "category": "هولدر و پایه نگهدارنده",
        "brand": "یوسمز",
        "price": 210_000,
        "skin": "oily",
        "variants": [{"volume": 100}],
    },
    {
        "name": "کابل شارژ و انتقال داده USB-A",
        "category": "قاب و کاور گوشی",
        "brand": "روموس",
        "price": 480_000,
        "skin": "oily",
        "variants": [{"volume": 200}],
    },
    {
        "name": "محافظ لنز دوربین گوشی",
        "category": "شارژر و آداپتور",
        "brand": "سامسونگ",
        "price": 1_050_000,
        "skin": "sensitive",
        "variants": [{"volume": 15}],
    },
    {
        "name": "Dr. Jart+ Cicapair Tiger Grass Cream",
        "category": "قاب~گوشی",
        "brand": "Dr. Jart+",
        "price": 1_890_000,
        "discount": 12,
        "skin": "sensitive",
        "cruelty_free": True,
        "variants": [{"volume": 50}],
    },
    # ── لوازم شارژ و اتصال ────────────────────────────────────────────────────────
    {
        "name": "کابل شارژ لایتنینگ بادوام",
        "category": "کابل شارژ",
        "brand": "هویت",
        "price": 720_000,
        "skin": "combination",
        "spf": 15,
        "variants": [
            {"color": "سفید", "volume": 30},
            {"color": "نقره‌ای", "volume": 30},
            {"color": "خاکستری", "volume": 30},
        ],
    },
    {
        "name": "هندزفری بلوتوثی بی‌سیم",
        "category": "هندزفری و هدفون",
        "brand": "هویت",
        "price": 340_000,
        "variants": [{"color": "مشکی"}],
    },
    {
        "name": "هدفون بی‌سیم با حذف نویز",
        "category": "هندزفری و هدفون",
        "brand": "مک‌دودو",
        "price": 275_000,
        "discount": 10,
        "variants": [{"color": "مشکی"}, {"color": "سرمه‌ای"}],
    },
    {
        "name": "پاوربانک باریک ۱۰۰۰۰ میلی‌آمپر",
        "category": "پاوربانک",
        "brand": "شیائومی",
        "price": 285_000,
        "discount": 15,
        "cruelty_free": True,
        "variants": [
            {"color": "صورتی"},
            {"color": "قرمز"},
            {"color": "طلایی", "extra": 10_000},
            {"color": "نارنجی"},
        ],
    },
    {
        "name": "پاوربانک مگ‌سیف مغناطیسی",
        "category": "پاوربانک",
        "brand": "مک‌دودو",
        "price": 360_000,
        "variants": [{"color": "بنفش"}, {"color": "صورتی"}],
    },
    {
        "name": "مبدل USB-C به جک ۳.۵ میلی‌متری",
        "category": "مبدل و تبدیل‌کننده",
        "brand": "شیائومی",
        "price": 95_000,
        "variants": [
            {"color": "قرمز"},
            {"color": "بنفش"},
            {"color": "طلایی"},
        ],
    },
    # ── ذخیره‌سازی و صوت ─────────────────────────────────────────────────
    {
        "name": "کابل شارژ سریع USB-C دو متری",
        "category": "اسپیکر و هدفون",
        "brand": "انکر",
        "price": 265_000,
        "discount": 10,
        "hair": "all",
        "variants": [{"volume": 250}, {"volume": 400, "extra": 120_000}],
    },
    {
        "name": "کارت حافظه microSD ظرفیت ۱۲۸ گیگابایت",
        "category": "کارت حافظه و فلش",
        "brand": "یوسمز",
        "price": 410_000,
        "hair": "all",
        "variants": [{"volume": 250}],
    },
    {
        "name": "فلش مموری USB 3.0 ظرفیت ۶۴ گیگابایت",
        "category": "لوازم جانبی و قطعات",
        "brand": "یوسمز",
        "price": 340_000,
        "hair": "curly",
        "organic": True,
        "variants": [{"volume": 100}],
    },
    {
        "name": "اسپیکر بلوتوثی قابل حمل",
        "category": "لوازم جانبی و قطعات",
        "brand": "یوگرین",
        "price": 1_150_000,
        "hair": "all",
        "variants": [{"volume": 90}],
    },
    # ── قاب و کاور ──────────────────────────────────────────────────
    {
        "name": "قاب ضدضربه گوشی با لبه‌های تقویت‌شده",
        "category": "قاب گوشی",
        "brand": "شیائومی",
        "price": 2_150_000,
        "gender": "female",
        "variants": [{"volume": 100}],
    },
    {
        "name": "قاب شفاف ضدزردی گوشی",
        "category": "قاب تبلت",
        "brand": "شیائومی",
        "price": 2_350_000,
        "gender": "male",
        "variants": [{"volume": 100}],
    },
    # ── محافظت و نگهداری ────────────────────────────────────────────────
    {
        "name": "محافظ لنز دوربین با پوشش مقاوم",
        "category": "محافظ لنز و بدنه",
        "brand": "بیسوس",
        "price": 275_000,
        "variants": [{"volume": 250}, {"volume": 400, "extra": 90_000}],
    },
    {
        "name": "پایه نگهدارنده موبایل رومیزی",
        "category": "محافظ لنز و بدنه",
        "brand": "بیسوس",
        "price": 140_000,
        "variants": [{"volume": 75}],
    },
    {
        "name": "هولدر دریچه کولری خودرو",
        "category": "پایه و نگهدارنده",
        "brand": "بیسوس",
        "price": 185_000,
        "gender": "male",
        "variants": [{"volume": 150}],
    },
]

SHORT_DESCRIPTIONS = [
    "طراحی سبک و جمع‌وجور برای استفاده روزانه.",
    "اتصال پایدار و استفاده آسان؛ مناسب استفاده روزمره.",
    "ساخته‌شده از مواد اولیه باکیفیت و بادوام.",
    "انتخابی کاربردی برای محافظت و استفاده مطمئن.",
]
DESCRIPTIONS = [
    "این محصول با طراحی کاربردی و بدنه‌ای مقاوم، برای استفاده روزانه "
    "مناسب است. قطعات آن با دقت انتخاب شده‌اند و در استفاده منظم "
    "عملکرد قابل اعتمادی ارائه می‌دهد. پیش از استفاده، سازگاری آن با "
    "مدل گوشی یا درگاه دستگاه خود را بررسی کنید.",
    "بدنه‌ای خوش‌ساخت دارد و استفاده از آن آسان است. اتصال مطمئنی "
    "فراهم می‌کند و برای استفاده روزمره مناسب است. با بسیاری از دستگاه‌های "
    "سازگار با درگاه مربوطه هم‌خوانی دارد.",
]
USAGE = [
    "لوازم جانبی را مطابق نوع درگاه و راهنمای دستگاه متصل کنید "
    "و پیش از استفاده از اتصال صحیح آن مطمئن شوید.",
]
WARNINGS = [
    "از کشیدن یا خم‌کردن شدید کابل خودداری کنید. در صورت مشاهده آسیب "
    "در بدنه یا کابل، استفاده را متوقف کنید. دور از رطوبت نگه‌داری شود.",
]
INGREDIENTS = "Aqua, Glycerin, Niacinamide, Tocopherol, Parfum"

REVIEW_NAMES = [
    "سارا احمدی",
    "مریم کریمی",
    "نگار رضایی~فر",
    "زهرا حسینی",
    "الهام محمدی",
    "فاطمه موسوی",
    "علیرضا نوری",
    "پریسا جعفری",
    "نسترن صادقی",
    "مهدی کاظمی",
    "الهه رحیمی",
    "نیلوفر عباسی",
]
REVIEW_HEADLINES = [
    "خیلی راضی هستم",
    "کیفیت ساخت عالی",
    "ارزش خرید دارد",
    "با گوشی من سازگار بود",
    "بسته‌بندی مرتب",
    "عملکرد خوب در استفاده روزانه",
    "کیفیت معمولی بود",
    "دوباره می‌خرم",
]
REVIEW_COMMENTS = [
    "چند روزه استفاده می‌کنم و عملکردش خوبه. کیفیت ساخت قابل قبوله.",
    "بسته‌بندی مرتب بود و سریع به دستم رسید. کیفیت محصول با قیمتش همخوانی داره.",
    "با مدل گوشی من کاملاً سازگاره و به‌خوبی از بدنه محافظت می‌کنه.",
    "اتصالش پایدار و سرعت شارژش خوبه، فقط کاش کابلش بلندتر بود.",
    "انتظار بیشتری داشتم؛ بد نیست ولی کیفیتش می‌توانست بهتر باشد.",
    "همون چیزیه که توضیح داده شده. قیمتش نسبت به بقیه فروشگاه‌ها مناسب‌تره.",
]


def get_or_create_named(model, raw_name, lookup=None, **fields):
    """
    Idempotent get-or-create that goes through the REAL ``save()`` slug path.

    Looks the row up by the NORMALISED name (what is stored) but creates it from
    the RAW name, so ``save()`` still sees the ZWNJ word boundaries. Never
    passes ``slug``. Returns ``(obj, created)``.
    """
    lookup = lookup or {}
    existing = model.objects.filter(
        name=normalize_persian_text(raw_name), **lookup
    ).first()
    if existing:
        return existing, False
    obj = model(name=raw_name, **lookup, **fields)
    obj.save()
    return obj, True


class Command(BaseCommand):
    help = "Seed the shop with realistic Persian cosmetics demo data"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing shop data before seeding",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(RNG_SEED)

        if options["clear"]:
            self.stdout.write("Clearing existing shop data...")
            Review.objects.all().delete()
            ProductColor.objects.all().delete()
            Product.objects.all().delete()  # cascades to variants/images
            Color.objects.all().delete()
            Brand.objects.all().delete()
            Category.objects.all().delete()
            self.stdout.write(self.style.SUCCESS("Cleared."))

        # ── Categories ───────────────────────────────────────────────────
        self.stdout.write("Creating categories...")
        categories = {}
        for parent_name, subs in CATEGORIES:
            parent, _ = get_or_create_named(Category, z(parent_name), {"parent": None})
            categories[parent_name] = parent
            for sub_name in subs:
                sub, _ = get_or_create_named(Category, z(sub_name), {"parent": parent})
                categories[sub_name] = sub
        self.stdout.write(self.style.SUCCESS(f"  {len(categories)} categories."))

        # ── Brands ───────────────────────────────────────────────────────
        self.stdout.write("Creating brands...")
        brands, countries = {}, {}
        for name, country in BRANDS:
            brands[name], _ = get_or_create_named(Brand, z(name))
            countries[name] = country
        self.stdout.write(self.style.SUCCESS(f"  {len(brands)} brands."))

        # ── Colors ───────────────────────────────────────────────────────
        colors = {}
        for name, hex_code in COLORS:
            colors[name], _ = Color.objects.get_or_create(
                name=normalize_persian_text(z(name)), defaults={"hex_code": hex_code}
            )

        # ── Products (+ variants, colors, reviews) ───────────────────────
        self.stdout.write("Creating products...")
        created = 0
        for index, spec in enumerate(PRODUCTS):
            brand = brands[spec["brand"]]
            product, was_created = get_or_create_named(
                Product,
                z(spec["name"]),
                {"brand": brand},
                category=categories[spec["category"]],
                short_description=rng.choice(SHORT_DESCRIPTIONS),
                description=rng.choice(DESCRIPTIONS),
                ingredients=INGREDIENTS,
                usage_instructions=USAGE[0],
                warnings=WARNINGS[0],
                country_of_origin=countries[spec["brand"]],
                price=to_whole_toman_rial(spec["price"] * 10),
                stock=0,
                is_new=index % 5 == 0,
                is_sale=bool(spec.get("discount")),
                is_vegan=spec.get("vegan", False),
                is_cruelty_free=spec.get("cruelty_free", False),
                is_organic=spec.get("organic", False),
                skin_type=spec.get("skin", ""),
                hair_type=spec.get("hair", ""),
                gender=spec.get("gender", "unisex"),
                spf=spec.get("spf"),
            )
            if not was_created:
                continue
            created += 1
            self._create_variants(product, spec, colors, rng)
            self._create_reviews(product, rng)

        self.stdout.write(
            self.style.SUCCESS(
                f"  {created} new products ({Product.objects.count()} total)."
            )
        )

        self._verify_slugs()
        self.stdout.write(self.style.SUCCESS("\n✅  Shop seeding complete!"))
        self.stdout.write(
            "  Note: product images/thumbnails must be uploaded via admin or API."
        )

    # ------------------------------------------------------------------ #

    def _create_variants(self, product, spec, colors, rng):
        discount = spec.get("discount")
        in_stock_somewhere = False
        total_stock = 0
        prices = []
        for position, v in enumerate(spec["variants"]):
            original = to_whole_toman_rial((spec["price"] + v.get("extra", 0)) * 10)
            price = (
                to_whole_toman_rial(original * (100 - discount) / 100)
                if discount
                else original
            )
            # Make sure at least one variant is purchasable; allow the odd
            # sold-out variant so the out-of-stock UI has something to show.
            stock = (
                rng.choice([0, 4, 12, 30, 60]) if position else rng.choice([12, 30, 60])
            )
            in_stock_somewhere |= stock > 0
            total_stock += stock
            color = colors[v["color"]] if "color" in v else None
            ProductVariant.objects.create(
                product=product,
                color=color,
                volume_ml=v.get("volume"),
                price=price,
                original_price=original if discount else None,
                stock=stock,
                is_active=True,
            )
            prices.append(price)
            if color is not None:
                ProductColor.objects.get_or_create(product=product, color=color)
        assert in_stock_somewhere
        Product.objects.filter(pk=product.pk).update(
            price=min(prices),
            original_price=(
                to_whole_toman_rial(spec["price"] * 10) if discount else None
            ),
            stock=total_stock,
        )

    def _create_reviews(self, product, rng):
        ratings = []
        for _ in range(rng.randint(2, 5)):
            rating = rng.choice([3, 4, 4, 5, 5, 5])
            ratings.append(rating)
            Review.objects.create(
                product=product,
                name=z(rng.choice(REVIEW_NAMES)),
                rating=rating,
                headline=rng.choice(REVIEW_HEADLINES),
                comment=rng.choice(REVIEW_COMMENTS),
                is_verified_purchase=rng.random() < 0.5,
                is_approved=True,
            )
        Product.objects.filter(pk=product.pk).update(
            rating=round(sum(ratings) / len(ratings), 1),
            reviews_count=len(ratings),
        )

    def _verify_slugs(self):
        """Fail loudly if the real save() path produced any empty/malformed slug."""
        bad = []
        for model in (Category, Brand, Product):
            for obj in model.objects.all():
                if not VALID_SLUG.match(obj.slug):
                    bad.append(f"{model.__name__} #{obj.pk} {obj.name!r}: {obj.slug!r}")
        if bad:
            raise CommandError(
                "Slug generation produced invalid slugs:\n  " + "\n  ".join(bad)
            )
        self.stdout.write("  Sample slugs (name -> slug):")
        for product in Product.objects.order_by("pk")[:4]:
            self.stdout.write(f"    {product.name}  ->  {product.slug}")
        self.stdout.write(
            self.style.SUCCESS(
                "  All category/brand/product slugs are valid and non-empty."
            )
        )

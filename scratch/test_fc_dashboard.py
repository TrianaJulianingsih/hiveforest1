import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cfg.settings")
django.setup()


from django.test import Client
from django.contrib.auth import get_user_model

User = get_user_model()
u = User.objects.filter(is_superuser=True).first()
c = Client()
if u:
    c.force_login(u)

res = c.get("/en/bom/freight-cost/freightcost/dashboard/")
print("Status:", res.status_code)
content = res.content.decode("utf-8", errors="ignore")
print("Has select2 on filter-year:", 'id="filter-year" name="year" class="form-control select2' in content)
print("Has select2 on filter-month:", 'id="filter-month" name="month" class="form-control select2' in content)
print("Has select2 on filter-burden:", 'id="filter-burden" name="burden_type" class="form-control select2' in content)
print("Has select2 on filter-expedition:", 'id="filter-expedition" name="expedition" class="form-control select2' in content)
print("Has select2 on filter-branch:", 'id="filter-branch" name="branch" class="form-control select2' in content)
print("Has Centered Arrow CSS:", "position: static !important;" in content and "top: 0 !important;" in content)

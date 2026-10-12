from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import translation
from django.utils.translation import gettext_lazy as _
from django.conf import settings
from apps.base.models.userprofile_models import UserProfile
from apps.base.forms.profile_forms import UserProfileForm


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            saved_profile = form.save()
            lang = saved_profile.language or 'id'
            translation.activate(lang)
            request.session[translation.LANGUAGE_SESSION_KEY] = lang
            messages.success(
                request,
                _("Pengaturan profil berhasil diperbarui.") if lang == 'id' else "Profile settings updated successfully."
            )
            response = redirect('profile')
            response.set_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                lang,
                max_age=settings.LANGUAGE_COOKIE_AGE,
                path=settings.LANGUAGE_COOKIE_PATH,
                domain=settings.LANGUAGE_COOKIE_DOMAIN,
                secure=settings.LANGUAGE_COOKIE_SECURE,
                httponly=settings.LANGUAGE_COOKIE_HTTPONLY,
                samesite=settings.LANGUAGE_COOKIE_SAMESITE,
            )
            return response
        else:
            messages.error(
                request,
                _("Terdapat kesalahan pada formulir profil.") if translation.get_language() == 'id' else "Please correct the errors in the profile form."
            )
    else:
        form = UserProfileForm(instance=profile)
    return render(request, 'profile.html', {'form': form, 'profile': profile})
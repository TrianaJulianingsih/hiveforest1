from django import forms
from dal import autocomplete

from apps.base.models.people_models import Person
from apps.crm.models.kpdm_models import KPDMContact


class KPDMContactForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['person'].queryset = Person.objects.filter(deleted=False).order_by('name')
        self.fields['person'].empty_label = 'Select Person'
        self.fields['person'].required = True
        self.fields['status'].required = False
        self.fields['status'].initial = KPDMContact._meta.get_field('status').default

    def clean_person(self):
        person = self.cleaned_data.get('person')
        if person:
            active_qs = KPDMContact.objects.filter(person=person, deleted=False)
            if self.instance.pk:
                active_qs = active_qs.exclude(pk=self.instance.pk)
            if active_qs.exists():
                raise forms.ValidationError('Person ini sudah terdaftar sebagai KPDM Contact.')

            if not self.instance.pk:
                existing = KPDMContact.objects.filter(person=person, deleted=True).first()
                if existing:
                    self.instance = existing
                    self.instance.deleted = False
                    self.instance.dat = None
                    self.instance.dby = None
        return person

    class Meta:
        model = KPDMContact
        fields = [
            'person',
            'description',
            'status',
            'remark',
        ]
        widgets = {
            'person': autocomplete.ModelSelect2(
                url='crm:person-autocomplete',
                attrs={
                    'data-placeholder': 'Select Person',
                    'data-minimum-input-length': 3,
                    'data-allow-clear': 'true',
                    'data-theme': 'bootstrap4',
                    'class': 'form-control',
                }
            ),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
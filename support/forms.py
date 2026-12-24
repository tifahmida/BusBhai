
from django import forms

from support.models import Complaint
from bookings.models import Booking


class ComplaintForm(forms.ModelForm):

    class Meta:

        model = Complaint

        fields = [
            'category',
            'booking',
            'description',
            'reported_amount',
            'expected_amount',
        ]

        widgets = {

            'category': forms.Select(
                attrs={
                    'class': 'form-control',
                }
            ),

            'booking': forms.Select(
                attrs={
                    'class': 'form-control',
                }
            ),

            'description': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 5,
                    'placeholder': 'Explain your complaint in detail...',
                }
            ),

            'reported_amount': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Amount you were charged',
                    'min': '0',
                    'step': '0.01',
                }
            ),

            'expected_amount': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'placeholder': 'Amount you expected to pay',
                    'min': '0',
                    'step': '0.01',
                }
            ),
        }

    def __init__(self, *args, **kwargs):

        user = kwargs.pop('user')

        super().__init__(*args, **kwargs)

        
        self.fields['booking'].queryset = (
            Booking.objects.filter(
                passenger=user
            ).order_by('-created_at')
        )

        
        self.fields['booking'].required = False

        self.fields['reported_amount'].required = False
        self.fields['expected_amount'].required = False

        self.fields['description'].required = True

    def clean(self):

        cleaned_data = super().clean()

        reported_amount = cleaned_data.get('reported_amount')
        expected_amount = cleaned_data.get('expected_amount')

        if reported_amount is not None and reported_amount < 0:
            self.add_error(
                'reported_amount',
                'Reported amount cannot be negative.'
            )

        if expected_amount is not None and expected_amount < 0:
            self.add_error(
                'expected_amount',
                'Expected amount cannot be negative.'
            )

        return cleaned_data

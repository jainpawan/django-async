from django import forms


from .models import Error


class ErrorChangeForm(forms.ModelForm):
    job = forms.CharField(max_length=64, required=False)

    class Meta:
        model = Error
        fields = "__all__"
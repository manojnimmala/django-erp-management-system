from django import forms

from .models import Employee


class EmployeeForm(forms.ModelForm):
    class Meta:
        model = Employee
        fields = ['name', 'job_title', 'phone', 'email', 'salary', 'joined']
        widgets = {'joined': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')}

    def clean_email(self):
        email = self.cleaned_data['email']
        same_email = Employee.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if same_email.exists():
            raise forms.ValidationError('An employee with this email already exists.')
        return email


class EditEmployeeForm(EmployeeForm):
    class Meta(EmployeeForm.Meta):
        fields = EmployeeForm.Meta.fields + ['active']

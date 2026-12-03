# pyrefly: ignore[missing-import]
from django import forms
# pyrefly: ignore[missing-import]
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
# pyrefly: ignore[missing-import]
from django.utils import timezone

from .models import Department, DisplayDevice, DisplaySchedule, Feedback, Notice, User


class StudentRegistrationForm(UserCreationForm):
    """Registration form for students and college employees."""

    first_name = forms.CharField(max_length=150, required=True)
    last_name = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=True)
    roll_no = forms.CharField(max_length=30, required=False, label='Roll No / Employee ID')
    department = forms.ModelChoiceField(
        queryset=Department.objects.all(),
        required=True,
        empty_label='Select Department',
    )

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'email',
            'roll_no',
            'department',
            'password1',
            'password2',
        )

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.role = User.ROLE_STUDENT
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    """Styled authentication form."""

    username = forms.CharField(
        widget=forms.TextInput(attrs={'placeholder': 'Enter your username', 'autofocus': True})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Enter your password'})
    )


class NoticeForm(forms.ModelForm):
    """Form for creating and editing notices."""

    publish_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        initial=timezone.now,
    )
    expiry_date = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
    )

    class Meta:
        model = Notice
        fields = [
            'title',
            'description',
            'category',
            'department',
            'priority',
            'status',
            'publish_date',
            'expiry_date',
            'attachment',
        ]
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g., Semester Examination Routine Published'}),
            'description': forms.Textarea(
                attrs={'rows': 5, 'placeholder': 'Enter complete notice details, instructions, venue, or schedule...'}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['department'].empty_label = 'All Departments (Campus-wide)'
        self.fields['department'].required = False
        if self.instance and self.instance.pk:
            if self.instance.publish_date:
                local_pub = timezone.localtime(self.instance.publish_date)
                self.initial['publish_date'] = local_pub.strftime('%Y-%m-%dT%H:%M')
            if self.instance.expiry_date:
                local_exp = timezone.localtime(self.instance.expiry_date)
                self.initial['expiry_date'] = local_exp.strftime('%Y-%m-%dT%H:%M')
        else:
            local_now = timezone.localtime(timezone.now())
            self.initial['publish_date'] = local_now.strftime('%Y-%m-%dT%H:%M')

    def clean(self):
        cleaned = super().clean()
        publish_date = cleaned.get('publish_date')
        expiry_date = cleaned.get('expiry_date')
        if publish_date and expiry_date and expiry_date <= publish_date:
            self.add_error('expiry_date', 'Expiry date must be later than the publish date.')
        return cleaned


class FeedbackForm(forms.ModelForm):
    """Form for students/employees to submit feedback."""

    class Meta:
        model = Feedback
        fields = ['notice', 'rating', 'comments']
        widgets = {
            'rating': forms.Select(
                choices=[
                    (5, '5 - Very Clear & Helpful'),
                    (4, '4 - Helpful'),
                    (3, '3 - Neutral'),
                    (2, '2 - Needs Clarification'),
                    (1, '1 - Unclear / Issue'),
                ]
            ),
            'comments': forms.Textarea(
                attrs={'rows': 4, 'placeholder': 'Share your questions, remarks, or feedback on this notice...'}
            ),
        }

    def __init__(self, *args, **kwargs):
        hide_notice_select = kwargs.pop('hide_notice_select', False)
        super().__init__(*args, **kwargs)
        self.fields['notice'].queryset = Notice.objects.active().order_by('-publish_date')
        self.fields['notice'].empty_label = 'General Portal Feedback'
        self.fields['notice'].required = False
        if hide_notice_select:
            self.fields['notice'].widget = forms.HiddenInput()


class DisplayDeviceForm(forms.ModelForm):
    """Form to register or update a Digital Notice Board display terminal."""

    class Meta:
        model = DisplayDevice
        fields = ['device_name', 'location', 'department', 'screen_status', 'rotation_seconds']
        widgets = {
            'device_name': forms.TextInput(attrs={'placeholder': 'e.g., Main Lobby Display'}),
            'location': forms.TextInput(attrs={'placeholder': 'e.g., Administrative Block Ground Floor'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['department'].empty_label = 'All Departments'
        self.fields['department'].required = False


class DisplayScheduleForm(forms.ModelForm):
    """Form to schedule a notice onto a specific display board device."""

    start_time = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        initial=timezone.now,
    )
    end_time = forms.DateTimeField(
        required=False,
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
    )

    class Meta:
        model = DisplaySchedule
        fields = ['device', 'notice', 'start_time', 'end_time', 'duration_seconds', 'priority_override', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['notice'].queryset = Notice.objects.filter(status=Notice.STATUS_PUBLISHED).order_by('-publish_date')
        self.fields['priority_override'].required = False
        local_now = timezone.localtime(timezone.now())
        self.initial['start_time'] = local_now.strftime('%Y-%m-%dT%H:%M')

    def clean(self):
        cleaned = super().clean()
        start_time = cleaned.get('start_time')
        end_time = cleaned.get('end_time')
        if start_time and end_time and end_time <= start_time:
            self.add_error('end_time', 'End time must be after start time.')
        return cleaned

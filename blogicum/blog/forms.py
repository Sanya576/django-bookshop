from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from django.utils import timezone

from .models import Comment, Post, Receipt

User = get_user_model()


class RegistrationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email")


class PostForm(forms.ModelForm):
    pub_date = forms.DateTimeField(
        initial=timezone.now,
        input_formats=("%Y-%m-%dT%H:%M",),
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M",
            attrs={"type": "datetime-local"},
        ),
        label="Дата и время публикации",
    )

    class Meta:
        model = Post
        labels = {"title": "Название книги", "text": "Аннотация", "category": "Жанр",
                  "location": "Стеллаж", "image": "Обложка"}
        fields = (
            "title",
            "writer",
            "publisher",
            "text",
            "pub_date",
            "location",
            "category",
            "image",
        )


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("text",)
        widgets = {
            "text": forms.Textarea(attrs={"rows": 3}),
        }

class ReceiptForm(forms.ModelForm):
    quantity = forms.IntegerField(label="Количество экземпляров", min_value=1)

    class Meta:
        model = Receipt
        fields = ("location", "quantity")

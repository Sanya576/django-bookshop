import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from blog.models import Post, Receipt


@pytest.fixture
def catalog(db):
    call_command("loaddata", "db.json", verbosity=0)
    return Post.objects.get(title="Остров сокровищ")


def test_catalog_search(client, catalog):
    url = reverse("blog:index")
    for term in ("сОКРОВИЩ", "СТИВЕНСОН", "пиратских", catalog.publisher):
        page = client.get(url, {"q": term}).context["page_obj"]
        assert catalog in page
    assert not client.get(url, {"q": ".*"}).context["page_obj"].paginator.count
    response = client.get(url, {"q": "жюль верн", "genre": "fiction"})
    assert [book.title for book in response.context["page_obj"]] == ["Двадцать тысяч лье под водой"]
    for number, size in [(1, 10), (2, 2)]:
        response = client.get(url, {"page": number})
        assert len(response.context["page_obj"]) == size


def test_receiving_books(client, catalog):
    url = reverse("blog:receive_books", args=[catalog.pk])
    data = {"location": catalog.location_id, "quantity": 3}
    before = Receipt.objects.filter(post=catalog).count()
    assert client.post(url, data).status_code == 302
    other = get_user_model().objects.create_user("other")
    client.force_login(other)
    assert client.post(url, data).status_code == 404
    client.force_login(catalog.author)
    assert client.get(url).status_code == 200
    invalid = client.post(url, {**data, "quantity": 0})
    assert "quantity" in invalid.context["form"].errors
    assert Receipt.objects.filter(post=catalog).count() == before
    result = client.post(url, data, follow=True)
    assert Receipt.objects.filter(post=catalog).count() == before + 1
    assert list(result.context["shelves"])[0]["total"] == 6


def test_hidden_book_cannot_be_commented_on(client, catalog):
    catalog.is_published = False
    catalog.save(update_fields=["is_published"])
    client.force_login(get_user_model().objects.create_user("reader"))
    response = client.post(reverse("blog:add_comment", args=[catalog.pk]), {"text": "Отзыв"})
    assert response.status_code == 404
    assert not catalog.comments.exists()


@pytest.mark.django_db
def test_registration_and_file_password_reset(client, settings, tmp_path):
    import re
    from email import policy
    from email.parser import BytesParser

    settings.EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    settings.EMAIL_FILE_PATH = tmp_path
    password = "Catalog-pass-149!"
    response = client.post(reverse("registration"), {
        "username": "bookseller", "email": "seller@example.com",
        "password1": password, "password2": password,
    })
    assert response.url == reverse("login")
    assert client.login(username="bookseller", password=password)
    client.logout()
    assert client.post(reverse("password_reset"), {"email": "seller@example.com"}).status_code == 302
    letter, = tmp_path.iterdir()
    message = BytesParser(policy=policy.default).parsebytes(letter.read_bytes())
    reset_path = re.search(r"https?://[^/]+(/auth/reset/[^\s]+)", message.get_content()).group(1)
    confirm = client.get(reset_path, follow=True)
    assert confirm.context["validlink"]
    password = "Renewed-books-351!"
    changed = client.post(confirm.request["PATH_INFO"], {
        "new_password1": password, "new_password2": password,
    })
    assert changed.url == reverse("password_reset_complete")
    assert client.login(username="bookseller", password=password)

import re

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView

from .forms import CommentForm, PostForm, ProfileForm, ReceiptForm, RegistrationForm
from .models import Category, Comment, Post

User = get_user_model()
POSTS_PER_PAGE = 10


def catalog_posts():
    return Post.objects.select_related("author", "category", "location").annotate(
        comment_count=Count("comments")
    ).order_by("-pub_date", "-pk")


def published():
    return Q(is_published=True, category__is_published=True, pub_date__lte=timezone.now())


def visible_post(request, post_id):
    visibility = published()
    if request.user.is_authenticated:
        visibility |= Q(author=request.user)
    return get_object_or_404(catalog_posts().filter(visibility), pk=post_id)


def paginate_queryset(request, queryset):
    return Paginator(queryset, POSTS_PER_PAGE).get_page(request.GET.get("page"))


def index(request):
    books = catalog_posts().filter(published())
    query = request.GET.get("q", "").strip()
    # SQLite's default LIKE is case-insensitive only for ASCII.
    for term in query.split():
        pattern = re.escape(term)
        books = books.filter(
            Q(title__iregex=pattern) | Q(writer__iregex=pattern)
            | Q(publisher__iregex=pattern) | Q(text__iregex=pattern)
            | Q(category__title__iregex=pattern)
        )
    genre = request.GET.get("genre", "")
    if genre:
        books = books.filter(category__slug=genre)
    return render(request, "blog/index.html", {
        "page_obj": paginate_queryset(request, books), "query": query, "genre": genre,
        "categories": Category.objects.filter(is_published=True).order_by("title"),
    })


def post_detail(request, post_id):
    post = visible_post(request, post_id)
    return render_detail(request, post, CommentForm())


def render_detail(request, post, form):
    receipts = post.receipts.select_related("location")
    shelves = receipts.filter(location__is_published=True).values(
        "location_id", "location__name"
    ).annotate(total=Sum("quantity")).order_by("location__name", "location_id")
    return render(request, "blog/detail.html", {
        "post": post, "form": form, "comments": post.comments.select_related("author"),
        "receipts": receipts, "shelves": shelves,
    })


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category, slug=category_slug, is_published=True
    )
    posts = catalog_posts().filter(published(), category=category)
    return render(
        request,
        "blog/category.html",
        {"category": category, "page_obj": paginate_queryset(request, posts)},
    )


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = catalog_posts().filter(author=profile_user)
    if request.user != profile_user:
        posts = posts.filter(published())
    return render(
        request,
        "blog/profile.html",
        {
            "profile": profile_user,
            "page_obj": paginate_queryset(request, posts),
        },
    )


class RegistrationView(CreateView):
    form_class = RegistrationForm
    template_name = "registration/registration_form.html"
    success_url = reverse_lazy("login")


@login_required
def edit_profile(request):
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect("blog:profile", username=request.user.username)
    else:
        form = ProfileForm(instance=request.user)
    return render(request, "blog/user.html", {"form": form})


@login_required
def create_post(request):
    if request.method == "POST":
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            return redirect("blog:profile", username=request.user.username)
    else:
        form = PostForm()
    return render(request, "blog/create.html", {"form": form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect("blog:post_detail", post_id=post.pk)

    if request.method == "POST":
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            return redirect("blog:post_detail", post_id=post.pk)
    else:
        form = PostForm(instance=post)
    return render(request, "blog/create.html", {"form": form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect("blog:post_detail", post_id=post.pk)

    form = PostForm(instance=post)
    if request.method == "POST":
        post.delete()
        return redirect("blog:profile", username=request.user.username)
    return render(request, "blog/create.html", {"form": form})


@login_required
def add_comment(request, post_id):
    post = visible_post(request, post_id)
    if request.method != "POST":
        return redirect("blog:post_detail", post_id=post.pk)

    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
    else:
        return render_detail(request, post, form)
    return redirect("blog:post_detail", post_id=post.pk)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment, pk=comment_id, post_id=post_id
    )
    if comment.author != request.user:
        return redirect("blog:post_detail", post_id=post_id)

    if request.method == "POST":
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            return redirect("blog:post_detail", post_id=post_id)
    else:
        form = CommentForm(instance=comment)
    return render(
        request,
        "blog/comment.html",
        {"form": form, "comment": comment, "post": comment.post},
    )


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(
        Comment, pk=comment_id, post_id=post_id
    )
    if comment.author != request.user:
        return redirect("blog:post_detail", post_id=post_id)

    if request.method == "POST":
        comment.delete()
        return redirect("blog:post_detail", post_id=post_id)
    return render(
        request,
        "blog/comment.html",
        {"comment": comment, "post": comment.post},
    )

@login_required
def receive_books(request, post_id):
    post = get_object_or_404(Post, pk=post_id, author=request.user)
    form = ReceiptForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        receipt = form.save(commit=False)
        receipt.post = post
        receipt.save()
        return redirect("blog:post_detail", post_id=post.pk)
    return render(request, "blog/receipt.html", {"post": post, "form": form})

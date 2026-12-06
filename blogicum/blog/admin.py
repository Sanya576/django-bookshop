from django.contrib import admin

from .models import Category, Comment, Location, Post, Receipt


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("title", "slug", "is_published")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "is_published")


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "writer", "location", "author", "pub_date", "is_published")
    list_filter = ("is_published", "category")
    search_fields = ("title", "writer", "publisher", "text")


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("post", "author", "created_at")
    search_fields = ("text", "author__username")
admin.site.site_header = "Книжная полка · Управление магазином"


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = ("post", "location", "quantity", "received_at")
    list_filter = ("location",)

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse


def user_directory_path(instance, filename):
    """Save uploaded files under a folder named for the user."""
    return f'user_{instance.user.id}/{filename}'


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    bio = models.TextField(blank=True)
    profile_image = models.ImageField(
        upload_to=user_directory_path,
        default='default/profile_default.png',
        blank=True,
    )

    def __str__(self):
        return self.user.username

    @property
    def date_joined(self):
        return self.user.date_joined

    @property
    def followers_count(self):
        return self.user.following_received.count()

    @property
    def following_count(self):
        return self.user.following_given.count()


class Post(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='posts')
    content = models.TextField()
    image = models.ImageField(upload_to='posts/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Post by {self.user.username} at {self.created_at:%Y-%m-%d %H:%M}'

    def get_absolute_url(self):
        return reverse('home')

    @property
    def like_count(self):
        return self.likes.count()

    @property
    def comment_count(self):
        return self.comments.count()


class Comment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f'Comment by {self.user.username} on {self.post.id}'


class Like(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='likes')

    class Meta:
        unique_together = ('user', 'post')

    def __str__(self):
        return f'{self.user.username} likes post {self.post.id}'


class Follow(models.Model):
    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following_given',
    )
    following = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following_received',
    )

    class Meta:
        unique_together = ('follower', 'following')

    def __str__(self):
        return f'{self.follower.username} follows {self.following.username}'

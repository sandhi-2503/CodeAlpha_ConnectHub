from django.contrib import messages
from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import (
    CommentForm,
    LoginForm,
    PostForm,
    ProfileUpdateForm,
    UserRegistrationForm,
    UserUpdateForm,
)
from .models import Comment, Follow, Like, Post, Profile


def register(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            messages.success(request, 'Your account has been created. You can now log in.')
            return redirect('login')
    else:
        form = UserRegistrationForm()

    return render(request, 'social/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            messages.success(request, 'Welcome back!')
            return redirect('home')
    else:
        form = LoginForm()

    return render(request, 'social/login.html', {'form': form})


def logout_view(request):
    auth_logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')


@login_required
def home(request):
    posts = list(
        Post.objects.select_related('user', 'user__profile')
        .prefetch_related('likes', 'comments__user')
    )
    liked_post_ids = set(
        Like.objects.filter(user=request.user, post__in=posts).values_list('post_id', flat=True)
    )
    followed_user_ids = set(
        Follow.objects.filter(follower=request.user).values_list('following_id', flat=True)
    )
    for post in posts:
        # Templates cannot call QuerySet methods with arguments, so calculate this once in the view.
        post.is_liked_by_current_user = post.id in liked_post_ids
        post.is_followed_by_current_user = post.user_id in followed_user_ids

    stats = {
        'total_users': User.objects.count(),
        'total_posts': Post.objects.count(),
        'total_comments': Comment.objects.filter(post__user=request.user).count(),
        'total_likes': Like.objects.filter(post__user=request.user).count(),
    }
    comment_form = CommentForm()
    return render(request, 'social/home.html', {'posts': posts, 'stats': stats, 'comment_form': comment_form})


@login_required
def profile(request, username):
    visited_user = get_object_or_404(User, username=username)
    profile, _ = Profile.objects.get_or_create(user=visited_user)
    posts = visited_user.posts.all()
    is_following = False
    if request.user.is_authenticated and request.user != visited_user:
        is_following = Follow.objects.filter(follower=request.user, following=visited_user).exists()

    return render(request, 'social/profile.html', {
        'visited_user': visited_user,
        'profile': profile,
        'posts': posts,
        'is_following': is_following,
    })


@login_required
def edit_profile(request):
    if request.method == 'POST':
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user.profile)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile', username=request.user.username)
    else:
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=request.user.profile)

    return render(request, 'social/edit_profile.html', {
        'user_form': user_form,
        'profile_form': profile_form,
    })


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.user = request.user
            post.save()
            messages.success(request, 'Post created successfully.')
            return redirect('home')
    else:
        form = PostForm()
    return render(request, 'social/create_post.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if post.user != request.user:
        messages.error(request, 'You can only edit your own posts.')
        return redirect('home')

    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, 'Post updated successfully.')
            return redirect('profile', username=request.user.username)
    else:
        form = PostForm(instance=post)

    return render(request, 'social/edit_post.html', {'form': form, 'post': post})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if post.user != request.user:
        messages.error(request, 'You can only delete your own posts.')
    else:
        post.delete()
        messages.success(request, 'Post deleted successfully.')
    return redirect(request.META.get('HTTP_REFERER', reverse('home')))


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.user = request.user
            comment.post = post
            comment.save()
            messages.success(request, 'Comment added.')
        else:
            messages.error(request, 'Please enter a valid comment.')
    return redirect(request.META.get('HTTP_REFERER', reverse('home')))


@login_required
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id)
    if comment.user != request.user:
        messages.error(request, 'You can only delete your own comments.')
    else:
        comment.delete()
        messages.success(request, 'Comment deleted.')
    return redirect(request.META.get('HTTP_REFERER', reverse('home')))


@login_required
def toggle_like(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    like, created = Like.objects.get_or_create(user=request.user, post=post)
    if not created:
        like.delete()
        messages.info(request, 'You unliked the post.')
    else:
        messages.success(request, 'You liked the post.')
    return redirect(request.META.get('HTTP_REFERER', reverse('home')))


@login_required
def toggle_follow(request, username):
    target_user = get_object_or_404(User, username=username)
    if request.user == target_user:
        messages.error(request, 'You cannot follow yourself.')
        return redirect(request.META.get('HTTP_REFERER', reverse('profile', kwargs={'username': username})))

    follow, created = Follow.objects.get_or_create(follower=request.user, following=target_user)
    if not created:
        follow.delete()
        messages.info(request, f'You disconnected from {target_user.username}.')
    else:
        messages.success(request, f'You are now connected with {target_user.username}.')
    return redirect(request.META.get('HTTP_REFERER', reverse('profile', kwargs={'username': username})))


@login_required
def search_users(request):
    query = request.GET.get('q', '').strip()
    results = []
    if query:
        results = list(User.objects.filter(username__icontains=query).select_related('profile'))
        followed_user_ids = set(
            Follow.objects.filter(follower=request.user, following__in=results)
            .values_list('following_id', flat=True)
        )
        for result in results:
            result.is_followed_by_current_user = result.id in followed_user_ids
    return render(request, 'social/search.html', {'query': query, 'results': results})

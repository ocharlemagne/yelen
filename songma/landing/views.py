from django.shortcuts import render

def index(request):
    if request.user.is_authenticated:
        from django.shortcuts import redirect
        return redirect('dashboard:index')
    return render(request, 'landing/index.html')
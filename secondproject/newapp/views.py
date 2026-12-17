from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import permission_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .cart import Cart
from .forms import BookingForm, OrderForm
from .models import Menu, Order
from .serializers import AddItemSerializer, CheckoutSerializer


def home(request):
    featured = Menu.objects.filter(is_featured=True).order_by('id')[:6]
    return render(request, 'index.html', {'featured_items': featured})


def about(request):
    return render(request, 'about.html')


def form_view(request):
    form = BookingForm(request.POST if request.method == 'POST' else None)
    success = form.is_valid()
    if success:
        form.save()
    return render(request, 'reservation.html', {'form': form, 'reservation_successful': success})


def kitchen(request):
    pages = Paginator(Menu.objects.order_by('id'), 10)
    return render(request, 'kitchen.html', {'menu': pages.get_page(request.GET.get('page'))})


def menu_details(request, item_id):
    item = get_object_or_404(Menu, pk=item_id)
    if request.method == 'POST':
        return place_order(request, item_id)
    return render(request, 'menu_details.html', {'menu_item': item})


def place_order(request, item_id):
    item = get_object_or_404(Menu, pk=item_id, price__isnull=False)
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid() and form.cleaned_data['quantity'] > 0:
            order = form.save(commit=False)
            order.menu_item = item
            order.fulfilled = False
            order.save()
            return redirect('order_success')
    return redirect('menu_details', item_id=item_id)


def order_success(request):
    return render(request, 'order_success.html')


def view_cart(request):
    items = Cart(request).items()
    return render(request, 'cart.html', {
        'cart_items': items, 'grand_total': sum(item['subtotal'] for item in items),
    })


@require_POST
def add_to_cart(request, item_id):
    get_object_or_404(Menu, pk=item_id, price__isnull=False)
    data = AddItemSerializer(data=request.POST)
    if not data.is_valid():
        return redirect('menu_details', item_id=item_id)
    Cart(request).add(item_id, **data.validated_data)
    return redirect('view_cart')


@require_POST
def remove_from_cart(request, item_id):
    Cart(request).remove(item_id)
    return redirect('view_cart')


def checkout(request, errors=None):
    items = Cart(request).items()
    return render(request, 'checkout.html', {
        'cart_items': items, 'total': sum(item['subtotal'] for item in items),
        'errors': errors,
    })


@require_POST
def submit_order(request):
    cart = Cart(request)
    items = cart.items()
    if not items:
        return redirect('view_cart')
    data = CheckoutSerializer(data=request.POST)
    if not data.is_valid():
        return checkout(request, data.errors)
    cart.place_orders(items, **data.validated_data)
    return redirect('order_success')


@staff_member_required
@permission_required('newapp.view_order', raise_exception=True)
def print_tickets(request):
    ids = [i for i in request.GET.get('ids', '').split(',') if i.isdecimal() and len(i) <= 18]
    orders = Order.objects.filter(id__in=ids).select_related('menu_item')
    return render(request, 'order_ticket.html', {'orders': orders})

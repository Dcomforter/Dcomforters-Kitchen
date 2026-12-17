from django.db import transaction
from .models import Menu, Order

class Cart:
    def __init__(self, request):
        self.session = request.session
        cart = self.session.get('cart')
        if not cart:
            cart = self.session['cart'] = {}
        self.cart = cart
        for key, value in cart.items():
            if isinstance(value, int):
                cart[key] = {'quantity': value}

    def add(self, menu_item_id, quantity=1, order_notes=''):
        menu_item_id = str(menu_item_id)
        if menu_item_id in self.cart:
            self.cart[menu_item_id]['quantity'] += quantity
            if order_notes:
                self.cart[menu_item_id]['order_notes'] = order_notes
        else:
            self.cart[menu_item_id] = {'quantity': quantity}
            if order_notes:
                self.cart[menu_item_id]['order_notes'] = order_notes
        self.save()

    def remove(self, menu_item_id):
        menu_item_id = str(menu_item_id)
        if menu_item_id in self.cart:
            del self.cart[menu_item_id]
            self.save()

    def save(self):
        self.session['cart'] = self.cart
        self.session.modified = True

    def clear(self):
        self.session['cart'] = {}
        self.session.modified = True

    def items(self):
        cart_items = []
        for item_id, item_data in self.cart.items():
            try:
                menu_item = Menu.objects.get(id=int(item_id), price__isnull=False)
                quantity = item_data.get('quantity', 1)
                notes = item_data.get('order_notes', '')
                cart_items.append({
                    'menu_item': menu_item,
                    'quantity': quantity,
                    'notes': notes,
                    'subtotal': quantity * menu_item.price
                })
            except Menu.DoesNotExist:
                continue
        return cart_items

    @transaction.atomic
    def place_orders(self, items, customer_name, customer_email, notes, order_notes):
        orders = []
        for item in items:
            key = str(item['menu_item'].pk)
            instructions = [notes.get(key, item['notes']), order_notes]
            orders.append(Order.objects.create(
                menu_item=item['menu_item'], quantity=item['quantity'],
                customer_name=customer_name, customer_email=customer_email,
                order_notes='\n'.join(filter(None, instructions)), fulfilled=False,
            ))
        self.clear()
        return orders

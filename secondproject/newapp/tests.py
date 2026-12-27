import json
import re

from django.test import Client, TestCase
from django.urls import reverse
from django.utils.html import strip_tags
from .models import Booking, Menu, Order
from django_countries.fields import Country

class HTTPSClient(Client):
    def request(self, **request):
        request['wsgi.url_scheme'] = 'https'
        request['SERVER_PORT'] = '443'
        return super().request(**request)


class BookingModelTest(TestCase):

    def setUp(self):
        self.booking = Booking.objects.create(
            first_name="Jenkins",
            last_name="User",
            sex="Male",
            email="jenkins.user@jenkins.com",
            phone_number="4025639856",
            guest_count=2,
            country="US",
            comments="Looking forward to it!",
        )

    def test_booking_creation(self):
        self.assertTrue(isinstance(self.booking, Booking))
        self.assertEqual(self.booking.__str__(), "Jenkins : User : Male : 2 :US")

    def test_booking_fields(self):
        self.assertEqual(self.booking.first_name, "Jenkins")
        self.assertEqual(self.booking.last_name, "User")
        self.assertEqual(self.booking.sex, "Male")
        self.assertEqual(self.booking.email, "jenkins.user@jenkins.com")
        self.assertEqual(self.booking.phone_number, "4025639856")
        self.assertEqual(self.booking.guest_count, 2)
        self.assertEqual(self.booking.country, Country("US"))
        self.assertEqual(self.booking.comments, "Looking forward to it!")
        self.assertIsNotNone(self.booking.date)
        self.assertIsNotNone(self.booking.time)

class MenuModelTest(TestCase):

    def setUp(self):
        self.menu_item = Menu.objects.create(
            food_name="Jollof Rice",
            cuisine="Western African",
            item_description="A classic Western African dish",
            price=12.99,
            prep_time=30,
            calories=850
        )

    def test_menu_creation(self):
        self.assertTrue(isinstance(self.menu_item, Menu))
        self.assertEqual(self.menu_item.__str__(), "Jollof Rice : Western African : 12.99 : 30 : 850")

    def test_menu_fields(self):
        self.assertEqual(self.menu_item.food_name, "Jollof Rice")
        self.assertEqual(self.menu_item.cuisine, "Western African")
        self.assertEqual(self.menu_item.item_description, "A classic Western African dish")
        self.assertEqual(self.menu_item.price, 12.99)
        self.assertEqual(self.menu_item.prep_time, 30)
        self.assertEqual(self.menu_item.calories, 850)


class MenuAPITest(TestCase):
    client_class = HTTPSClient

    def setUp(self):
        self.menu_item = Menu.objects.create(
            food_name="Jollof Rice",
            cuisine="Western African",
            item_description="A classic Western African dish",
            price=12.99,
            prep_time=30,
            calories=850,
        )

    def test_menu_list_returns_items(self):
        response = self.client.get(reverse('api_menu_list'))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['food_name'], "Jollof Rice")

    def test_menu_order_creates_fulfilled_order(self):
        response = self.client.post(
            reverse('api_menu_order', args=[self.menu_item.id]),
            data=json.dumps({
                'customer_name': 'Jane Doe',
                'customer_email': 'jane@example.com',
                'quantity': 2,
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertEqual(order.quantity, 2)
        self.assertTrue(order.fulfilled)


class CartAPITest(TestCase):
    client_class = HTTPSClient

    def setUp(self):
        self.menu_item = Menu.objects.create(
            food_name="Jollof Rice",
            cuisine="Western African",
            item_description="A classic Western African dish",
            price=12.99,
            prep_time=30,
            calories=850,
        )

    def test_add_then_update_quantity(self):
        add_response = self.client.post(
            reverse('api_cart_add', args=[self.menu_item.id]),
            data=json.dumps({'quantity': 1}),
            content_type='application/json',
        )
        self.assertEqual(add_response.status_code, 201)

        patch_response = self.client.patch(
            reverse('api_cart_item', args=[self.menu_item.id]),
            data=json.dumps({'action': 'increase'}),
            content_type='application/json',
        )
        self.assertEqual(patch_response.status_code, 200)
        self.assertEqual(patch_response.json()['quantity'], 2)
        self.assertEqual(patch_response.json()['subtotal'], '25.98')

    def test_checkout_creates_unfulfilled_order_and_clears_cart(self):
        self.client.post(
            reverse('api_cart_add', args=[self.menu_item.id]),
            data=json.dumps({'quantity': 3}),
            content_type='application/json',
        )

        checkout_response = self.client.post(
            reverse('api_cart_checkout'),
            data=json.dumps({
                'customer_name': 'Jane Doe',
                'customer_email': 'jane@example.com',
            }),
            content_type='application/json',
        )
        self.assertEqual(checkout_response.status_code, 201)
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertEqual(order.quantity, 3)
        self.assertFalse(order.fulfilled)

        cart_response = self.client.get(reverse('api_cart_detail'))
        self.assertEqual(cart_response.json()['items'], [])


class StorefrontTests(TestCase):
    client_class = HTTPSClient
    def setUp(self):
        self.dish = Menu.objects.create(food_name='Jollof Rice', cuisine='Nigerian',
                                        price='12.50', is_featured=True)

    def test_homepage_promotional_banner(self):
        homepage = self.client.get('/')
        self.assertEqual(homepage.status_code, 200)
        banner = re.search(r'<div class="promo-banner">(.*?)</div>',
                           homepage.content.decode(), re.DOTALL)
        self.assertIsNotNone(banner, 'Homepage promotional banner is missing')
        self.assertTrue(strip_tags(banner.group(1)).strip(), 'Promotional banner is empty')

    def test_public_pages_and_pagination(self):
        self.assertContains(self.client.get('/'), 'Jollof Rice')
        for path in ['/about/', '/reservation/', '/cart/', '/checkout/',
                     '/kitchen/menu_details/1/', '/order_success/']:
            self.assertEqual(self.client.get(path).status_code, 200, path)
        Menu.objects.bulk_create([Menu(food_name=str(i), price=1) for i in range(10)])
        self.assertContains(self.client.get('/kitchen/'), '?page=2')
        self.assertNotContains(self.client.get('/kitchen/?page=2'), 'Jollof Rice')
        self.assertEqual(self.client.get('/api/menu/?featured=true').json()['count'], 1)

    def test_reservation(self):
        response = self.client.post('/reservation/', dict(first_name='Test', last_name='Guest',
            sex='Female', email='test@example.org', phone_number='1234567890',
            guest_count=2, country='US', comments='Window table'))
        self.assertContains(response, 'placed successfully')
        self.assertEqual(Booking.objects.count(), 1)

    def test_checkout_with_csrf_and_notes(self):
        browser = HTTPSClient(enforce_csrf_checks=True)
        browser.get('/kitchen/menu_details/1/')
        headers = {'HTTP_ORIGIN': 'https://testserver', 'HTTP_X_CSRFTOKEN': browser.cookies['csrftoken'].value}
        self.assertEqual(browser.patch('/api/cart/items/1/', {}, content_type='application/json').status_code, 403)
        browser.post('/cart/add/1/', {'quantity': 2, 'order_notes': 'No onions'}, **headers)
        self.assertContains(browser.get('/cart/'), '25.00')
        result = browser.patch('/api/cart/items/1/', {'action': 'increase'},
                               content_type='application/json', **headers)
        self.assertEqual(result.json()['subtotal'], '37.50')
        self.assertContains(browser.get('/checkout/'), '37.50')
        browser.post('/submit_order/', {'customer_name': 'Test'}, **headers)
        self.assertFalse(Order.objects.exists())
        result = browser.post('/submit_order/', dict(customer_name='Test',
            customer_email='test@example.org', order_notes='Pickup'), **headers)
        self.assertRedirects(result, '/order_success/')
        order = Order.objects.get()
        self.assertEqual(order.order_notes, 'No onions\nPickup')
        self.assertFalse(order.fulfilled)
        self.assertEqual(self.client.get('/orders/tickets/').status_code, 302)
        self.assertContains(browser.get('/cart/'), 'empty')

    def test_ticket_permission(self):
        from django.contrib.auth.models import User, Permission
        order = Order.objects.create(menu_item=self.dish, customer_name='Test Customer',
                                     customer_email='test@example.org')
        user = User.objects.create_user('staff', is_staff=True)
        self.client.force_login(user)
        path = '/orders/tickets/?ids=%s' % order.pk
        self.assertEqual(self.client.get(path).status_code, 403)
        user.user_permissions.add(Permission.objects.get(codename='view_order', content_type__app_label='newapp'))
        self.assertContains(self.client.get(path), 'Test Customer')

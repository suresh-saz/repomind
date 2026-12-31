from shop.repository import ProductRepository


class OrderService:
    def __init__(self):
        self.products = ProductRepository()

    def total(self, name, quantity):
        price = self.products.find_price(name)
        return price * quantity

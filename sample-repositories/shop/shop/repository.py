PRODUCTS = {"pen": 10.0, "book": 250.0}


class ProductRepository:
    def find_price(self, name):
        return PRODUCTS.get(name)

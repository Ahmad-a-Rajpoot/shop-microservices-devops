from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select


def place_order(driver, customer, product, quantity):
    driver.find_element(By.ID, "customer").send_keys(customer)
    Select(driver.find_element(By.ID, "product")).select_by_visible_text(product)
    box = driver.find_element(By.ID, "quantity")
    box.clear()
    box.send_keys(str(quantity))
    driver.find_element(By.ID, "place").click()
    return driver.find_element(By.ID, "message").text


def test_homepage_loads(driver):
    assert driver.title == "TechShop"
    assert driver.find_element(By.TAG_NAME, "h1").text == "TechShop"


def test_catalogue_lists_products(driver):
    assert len(driver.find_elements(By.CSS_SELECTOR, "#products .product")) == 6


def test_place_order_workflow(driver):
    message = place_order(driver, "Selenium User", "Wireless Mouse", 2)
    assert "placed: Wireless Mouse, total $37.00" in message
    latest = driver.find_element(By.CSS_SELECTOR, "#orders .order").text
    assert "Selenium User" in latest and "Wireless Mouse" in latest


def test_out_of_stock_order_is_rejected(driver):
    message = place_order(driver, "Selenium User", "Limited Edition Headset", 1)
    assert message == "Order failed: insufficient stock"


def test_required_name_blocks_submission(driver):
    driver.find_element(By.ID, "place").click()
    assert not driver.find_elements(By.ID, "message")

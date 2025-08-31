from flask import Flask, render_template, request, redirect, url_for, flash, session
import mysql.connector
from datetime import datetime, timedelta
import uuid
import os
from werkzeug.utils import secure_filename

#<================================================>

app = Flask(__name__)
app.secret_key = 'your_secret_key'

#<================================================>

def get_db_connection():
    try:
        con = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="p_cyberbyte"
        )
        return con
    except mysql.connector.Error as err:
        print(f"Error: {err}")
        return None

#<================================================>

@app.route('/')
def home():
    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())

    return render_template('index.html', total_cart_items=total_cart_items)

#<================================================>

@app.route('/terms')
def terms():
   return render_template('terms.html')

@app.route('/aboutus')
def aboutUs():
    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())
    
    return render_template('aboutUs.html', total_cart_items=total_cart_items)

#<================================================>

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        con = get_db_connection()
        if con is None:
            return redirect(url_for('login'))

        cursor = con.cursor(dictionary=True)
        query = "SELECT * FROM login WHERE email = %s AND password = %s"
        cursor.execute(query, (email, password))
        result = cursor.fetchone()

        if result:
            session['user_id'] = result['email']
            flash('Login Successful!', 'success')
            return redirect(url_for('home'))
        else:
            flash("Incorrect email or password.", "danger")
            return redirect(url_for('login'))

    return render_template('login.html')

#<================================================>

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        con = get_db_connection()
        if con is None:
            flash("Database connection failed", "danger")
            return redirect(url_for('signup'))

        cursor = con.cursor()

        cursor.execute("SELECT * FROM login WHERE email = %s", (email,))
        result = cursor.fetchone()

        if result:
            flash('Email already registered!', 'danger')
            return redirect(url_for('signup'))
        else:
            try:
                cursor.execute("INSERT INTO login (email, password) VALUES (%s, %s)", (email, password))
                con.commit()

                flash('Registration Successfully!', 'success')
                return redirect(url_for('login'))
            except mysql.connector.Error as err:
                flash(f"Error: {err}", "danger")
            finally:
                cursor.close()
                con.close()

    return render_template('signup.html')

#<================================================>

@app.route('/profile')
def profile():
    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())
    if 'user_id' not in session:
        flash('No user found, Please login.', 'danger')
        print("Flash message set")
        return redirect(url_for('login'))
    return render_template('profile.html', user_id=session['user_id'], total_cart_items=total_cart_items)

#<================================================>

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()  # Clear the session
    return redirect(url_for('home'))  # Redirect to home page

#<================================================>

# ORDERS
@app.route('/orders')
def orders():
    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())
    if 'user_id' not in session:
        flash('Please log in to view your orders.', 'danger')
        return redirect(url_for('login'))

    user_email = session['user_id']
    
    con = get_db_connection()
    cursor = con.cursor(dictionary=True)
    cursor.execute("SELECT * FROM orders WHERE email = %s", (user_email,))
    orders = cursor.fetchall()
    cursor.close()
    con.close()
    
    current_time = datetime.now()

    for order in orders:
        order_date = order['order_date']
        order['can_cancel'] = (current_time - order_date) <= timedelta(days=1)

    return render_template('orders.html', orders=orders, total_cart_items=total_cart_items)

#<================================================>

#Cancle Order
@app.route('/cancel_order', methods=['POST'])
def cancel_order():
    order_id = request.form.get('order_id')
    product_name = request.form.get('product_name')

    if not order_id or not product_name:
        flash('Order ID and product name are required.', 'danger')
        return redirect(url_for('orders'))

    con = get_db_connection()
    cursor = con.cursor()

    try:
        cursor.execute("SELECT order_date FROM orders WHERE order_id = %s", (order_id,))
        order = cursor.fetchone()

        if not order:
            flash('Order not found.', 'warning')
            return redirect(url_for('orders'))

        cursor.execute(
            "DELETE FROM orders WHERE order_id = %s AND product_name = %s",
            (order_id, product_name)
        )
        con.commit()

        if cursor.rowcount > 0:
            flash('Order cancelled successfully.', 'success')
        else:
            flash('Order not found or already cancelled.', 'warning')
    except mysql.connector.Error as err:
        flash(f"Error cancelling order: {err}", 'danger')
    finally:
        cursor.close()
        con.close()

    return redirect(url_for('orders'))

#<================================================>

# MAIN
@app.route('/main', methods=['GET'])
def main():
    con = get_db_connection()
    if con is None:
        flash("Database connection failed", "danger")
        return redirect(url_for('home'))

    cursor = con.cursor(dictionary=True)

    cursor.execute("SELECT DISTINCT category FROM producttb")
    categories = [row['category'] for row in cursor.fetchall()]

    selected_category = request.args.get('category', None)
    if selected_category:
        cursor.execute("SELECT * FROM producttb WHERE category = %s", (selected_category,))
    else:
        cursor.execute("SELECT * FROM producttb")
    
    products = cursor.fetchall()

    for product in products:
        if product['qyt'] == 0:
            product['stock_status'] = 'Out of Stock'
            product['can_add_to_cart'] = False
        elif product['qyt'] < 5:
            product['stock_status'] = 'Only few left'
            product['can_add_to_cart'] = True
        else:
            product['stock_status'] = 'In Stock'
            product['can_add_to_cart'] = True

    cursor.close()
    con.close()

    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())

    return render_template('main.html', products=products, categories=categories, selected_category=selected_category, total_cart_items=total_cart_items)

#<================================================>

# Product Detail Route
@app.route('/car_detail/<int:product_id>', methods=['GET'])
def car_detail(product_id):
    con = get_db_connection()
    if con is None:
        flash("Database connection failed", "danger")
        return redirect(url_for('main'))

    cursor = con.cursor(dictionary=True)

    cursor.execute("SELECT * FROM producttb WHERE id = %s", (product_id,))
    product = cursor.fetchone()

    cursor.close()
    con.close()
    
    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())

    if product is None:
        flash("Product not found", "warning")
        return redirect(url_for('main'))

    return render_template('car_detail.html', product=product, total_cart_items=total_cart_items)

#<================================================>

# Add to cart
@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    if 'cart' not in session:
        session['cart'] = {}

    product_id = request.form['product_id']

    if not isinstance(session['cart'], dict):
        session['cart'] = {} 

    if product_id in session['cart']:
        flash('Product is already added into your cart!', 'warning')
    else:
        session['cart'][product_id] = 1 
        flash('Product added to cart!', 'success')

    return redirect(url_for('main'))

#<================================================>

#View Cart
@app.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())
    
    if 'cart' not in session or not session['cart']:
        flash('Your cart is empty.', 'info')
        return render_template('cart.html', cart_items=[], total_price=0)

    cart = session['cart']

    con = get_db_connection()
    cursor = con.cursor(dictionary=True)
    format_strings = ','.join(['%s'] * len(cart))
    query = f"SELECT * FROM producttb WHERE id IN ({format_strings})"
    cursor.execute(query, tuple(cart))
    cart_items = cursor.fetchall()

    print(cart_items) 

    total_price = sum(item.get('product_price', 0) for item in cart_items)

    cursor.close()
    con.close()

    return render_template('cart.html', cart_items=cart_items, total_price=total_price, total_cart_items=total_cart_items)

#<================================================>

# Remove from Cart
@app.route('/remove_from_cart', methods=['POST'])
def remove_from_cart():
    product_id = request.form['product_id']

    if 'cart' in session:
        cart = session['cart']
        if product_id in cart:
            if cart[product_id] > 0:
                cart[product_id] -= 1 
                if cart[product_id] == 0:
                    del cart[product_id] 
                    flash('Product removed from cart.', 'success')
                else:
                    flash('Quantity decreased!', 'success')
            else:
                flash('Cannot reduce quantity below zero.', 'danger')  
        else:
            flash('Product not found in cart.', 'danger')

    return redirect(url_for('view_cart'))

#<================================================>

# CHECKOUT
@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    cart = session.get('cart', {})
    total_cart_items = sum(cart.values())
    
    if 'user_id' not in session:
        flash('You need to log in to proceed to checkout.', 'danger')
        return redirect(url_for('login'))
    
    con = get_db_connection()
    cursor = con.cursor(dictionary=True)

    user_id = session['user_id']
    cursor.execute("SELECT email FROM login WHERE email = %s", (user_id,))
    user = cursor.fetchone()
    user_email = user['email'] if user else ''

    if request.method == 'POST':
        name = request.form['name']
        mobile_number = request.form['mobile_number']
        email = request.form['email']
        address = request.form['address']
        state = request.form['state']
        pin_code = request.form['pin_code']
        city = request.form['city']
        payment_method = request.form['payment_method']

        cart = session['cart']
        quantities = request.form.getlist('quantities[]')
        product_ids = request.form.getlist('product_ids[]')

        for product_id, quantity in zip(product_ids, quantities):
            quantity = int(quantity)
            cursor.execute("SELECT * FROM producttb WHERE id = %s", (product_id,))
            product = cursor.fetchone()
            
            if product and product['qyt'] < quantity:
                flash(f'Insufficient stock for {product["product_name"]}. Available quantity: {product["qyt"]}.', 'danger')
                return redirect(url_for('checkout'))

        order_ids = [] 
        
        for product_id, quantity in zip(product_ids, quantities):
            quantity = int(quantity)
            cursor.execute("SELECT * FROM producttb WHERE id = %s", (product_id,))
            product = cursor.fetchone()
            
            if product:
                order_id = str(uuid.uuid4()) 

                product_total_price = product['product_price'] * quantity

                cursor.execute("""
                    INSERT INTO orders (order_id, image, name, mobile_number, state, pin_code, city, 
                    quantity, email, address, payment_method, product_name, product_price, total_price, order_date)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    order_id, product['product_image'], name, mobile_number, state, pin_code, city, 
                    quantity, email, address, payment_method, product['product_name'], product['product_price'], product_total_price, 
                    datetime.now()
                ))

                new_quantity = product['qyt'] - quantity
                cursor.execute("UPDATE producttb SET qyt = %s WHERE id = %s", (new_quantity, product_id))

                order_ids.append(order_id)

        con.commit()
        cursor.close()
        con.close()

        session.pop('cart', None) 

        return redirect(url_for('bill', order_ids=','.join(order_ids), total_cart_items=total_cart_items))

    else:
        cart = session['cart']
        format_strings = ','.join(['%s'] * len(cart))
        query = f"SELECT * FROM producttb WHERE id IN ({format_strings})"
        cursor.execute(query, tuple(cart.keys()))
        cart_items = cursor.fetchall()

        cursor.close()
        con.close()

        return render_template('checkout.html', cart_items=cart_items, user_email=user_email, user_id=user_id, total_cart_items=total_cart_items)

#<================================================>

# Bill 
@app.route('/bill')
def bill():
    order_ids = request.args.get('order_ids')
    
    if not order_ids:
        flash('No order ID provided.', 'danger')
        return redirect(url_for('home'))

    order_ids_list = order_ids.split(',')

    con = get_db_connection()
    cursor = con.cursor(dictionary=True)

    format_strings = ','.join(['%s'] * len(order_ids_list))
    query = f"SELECT * FROM orders WHERE order_id IN ({format_strings})"
    cursor.execute(query, tuple(order_ids_list))
    order_details = cursor.fetchall()

    if not order_details:
        flash('Order not found.', 'danger')
        return redirect(url_for('home'))
    
    cursor.close()
    con.close()

    order_info = order_details[0]

    return render_template('bill.html', order_info=order_info, order_details=order_details)


#<================================================>

# Show Bill
@app.route('/show_bill')
def showbill():
    order_id = request.args.get('order_id')
    
    if not order_id:
        flash('No order ID provided.', 'danger')
        return redirect(url_for('home'))

    try:
        con = get_db_connection()
        cursor = con.cursor(dictionary=True)
        
        query = "SELECT * FROM orders WHERE order_id = %s"
        cursor.execute(query, (order_id,))
        order_rows = cursor.fetchall()
        
        if not order_rows:
            flash('Order not found.', 'danger')
            return redirect(url_for('home'))

        order_info = {
            "order_date": order_rows[0]["order_date"],
            "name": order_rows[0]["name"],
            "email": order_rows[0]["email"],
            "mobile_number": order_rows[0]["mobile_number"],
            "address": order_rows[0]["address"],
            "city": order_rows[0]["city"],
            "state": order_rows[0]["state"],
            "pin_code": order_rows[0]["pin_code"],
            "payment_method": order_rows[0]["payment_method"],
            "total_price": order_rows[0]["total_price"],
        }

        order_items = [
            {
                "product_name": row["product_name"],
                "quantity": row["quantity"],
                "product_price": row["product_price"],
                "total_price": row["product_price"] * row["quantity"],
            }
            for row in order_rows
        ]

    except Exception as e:
        flash('An error occurred while fetching order details.', 'danger')
        print(f"Error: {e}") 
        return redirect(url_for('home'))
    
    finally:
        if cursor:
            cursor.close()
        if con:
            con.close()

    return render_template('show_bill.html', order_info=order_info, order_items=order_items)




#<================================================================================================>
#<================================================================================================>
#<======================================= Admin Panel Code =======================================>
#<================================================================================================>
#<================================================================================================>


#<================================================>

# ADMIN LOGIN
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        if conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM adminlogin WHERE email_id = %s AND admin_password = %s", (email, password))
            admin = cursor.fetchone()
            cursor.close()
            conn.close()

            if admin:
                session['admin_logged_in'] = True
                session['admin_email'] = admin['email_id']
                flash('Login successful', 'success')
                return redirect(url_for('admin_dashboard'))
            else:
                flash('Invalid username or password', 'error')
                return redirect(url_for('admin_login'))

    return render_template('admin/admin_login.html')
  
#<================================================>

# ADMIN PROFILE
@app.route('/admin_profile')
def admin_profile():
    if 'admin_logged_in' in session:
        admin_email = session.get('admin_email')
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM adminlogin WHERE email_id = %s", (admin_email,))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()

        return render_template('admin/admin_profile.html', admin=admin)
    else:
        flash('You need to log in first!', 'warning')
        return redirect(url_for('admin_login'))

#<================================================>

# ADMIN LOGOUT
@app.route('/logout', endpoint='custom_logout')
def logout():
    session.pop('admin_logged_in', None)
    session.pop('admin_email', None)
    flash('You have been logged out.', 'success')
    return redirect(url_for('admin_login'))


#<================================================>

#ADMIN DASHBAORD
@app.route('/admin')
def admin_dashboard():
    
    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    con = get_db_connection()
    if con is None:
        flash("Database connection failed", "danger")
        return redirect(url_for('home'))

    cursor = con.cursor(dictionary=True)
    
    cursor.execute("SELECT COUNT(*) AS total_users FROM login")
    total_users = cursor.fetchone()['total_users']
    
    cursor.execute("SELECT COUNT(*) AS total_orders FROM orders")
    total_orders = cursor.fetchone()['total_orders']
    
    cursor.execute("SELECT COUNT(*) AS total_products FROM producttb")
    total_products = cursor.fetchone()['total_products']
    
    
    cursor.close()
    con.close()

    return render_template('admin/admin_dashboard.html', total_users=total_users, total_orders=total_orders, total_products=total_products)

#<================================================>

#SEARCH USER
@app.route('/user', methods=['GET', 'POST'])
def user():
 
    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
 
    users = []
    if request.method == 'POST':
        email = request.form.get('email')
        con = get_db_connection()
        if con:
            cursor = con.cursor(dictionary=True)
            cursor.execute("SELECT * FROM login WHERE email LIKE %s", (email + '%',))
            users = cursor.fetchall()
            cursor.close()
            con.close()
    
    return render_template('admin/user.html', users=users)

#<================================================>

#VIEW ALL USER
@app.route('/view_all_users')
def view_all_users():
    
    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    if 'admin_logged_in' in session:
        admin_email = session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
 
    con = get_db_connection()
    if con:
        cursor = con.cursor(dictionary=True)
        cursor.execute("SELECT * FROM login")
        users = cursor.fetchall()
        cursor.close()
        con.close()
    else:
        users = []

    return render_template('admin/user.html', users=users)


#<================================================>
 
# ORDERS
@app.route('/aorder', methods=['GET', 'POST'])
def aorder():
    
    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    con = get_db_connection()
    if con is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('some_error_page'))

    cursor = con.cursor(dictionary=True)
    search_query = request.args.get('search', '')

    try:
        if search_query:
            cursor.execute("""
                SELECT * FROM orders 
                WHERE order_id LIKE %s OR name LIKE %s OR email LIKE %s OR city LIKE %s OR product_name LIKE %s
                OR order_date LIKE %s
            """, (f"{search_query}%", f"{search_query}%", f"{search_query}%", f"{search_query}%", f"{search_query}%", f"{search_query}%"))
        else:
            cursor.execute("SELECT * FROM orders")

        orders = cursor.fetchall()
        
        for order in orders:
            print("Image Path:", order['image'])

    except mysql.connector.Error as err:
        flash(f"Error fetching data: {err}", "error")
        orders = []
    finally:
        cursor.close()
        con.close()

    return render_template('admin/aorder.html', orders=orders, search_query=search_query)

#<================================================>

# PRODUCT
@app.route('/products')
def view_products():
    
    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    con = get_db_connection()
    if con is None:
        flash("Failed to connect to the database", "error")
        return redirect(url_for('home'))
    try:
        cursor = con.cursor(dictionary=True)
        cursor.execute("SELECT * FROM producttb")
        products = cursor.fetchall()
        cursor.close()
        con.close()
    except mysql.connector.Error as err:
        flash(f"Error retrieving products: {err}", "error")
        return redirect(url_for('home'))
    return render_template('admin/products.html', products=products)

#<================================================>

# SEARCH PRODUCT
@app.route('/products/search', methods=['POST'])
def search_product():

    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    search_query = request.form.get('search_query')
    con = get_db_connection()
    if con is None:
        flash("Failed to connect to the database", "error")
        return redirect(url_for('view_products'))
    try:
        cursor = con.cursor(dictionary=True)
        cursor.execute("SELECT * FROM producttb WHERE product_name LIKE %s", (f"{search_query}%",))
        products = cursor.fetchall()
        cursor.close()
        con.close()
    except mysql.connector.Error as err:
        flash(f"Error searching for products: {err}", "error")
        return redirect(url_for('view_products'))
    return render_template('admin/products.html', products=products)

#<================================================>

# INSERT PRODUCT

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
UPLOAD_FOLDER = 'static/uploads'

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/products/add', methods=['POST'])
def add_product():
    
    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    product_id = request.form.get('product_id')
    product_name = request.form.get('product_name')
    product_price = request.form.get('product_price')
    category = request.form.get('category')
    qyt = request.form.get('qyt')
    spec1 = request.form.get('spec1')
    spec2 = request.form.get('spec2')
    spec3 = request.form.get('spec3')
    spec4 = request.form.get('spec4')
    spec5 = request.form.get('spec5')

    product_image = request.files.get('product_image')
    if product_image and allowed_file(product_image.filename):
        filename = secure_filename(product_image.filename)
        
        if not os.path.exists(UPLOAD_FOLDER):
            os.makedirs(UPLOAD_FOLDER)
        image_path = os.path.join(UPLOAD_FOLDER, filename)
        product_image.save(image_path)
    else:
        flash("Invalid image format. Please upload a valid image.", "error")
        return redirect(url_for('view_products'))

    con = get_db_connection()
    if con is None:
        flash("Failed to connect to the database", "error")
        return redirect(url_for('view_products'))

    try:
        cursor = con.cursor()

        cursor.execute("SELECT COUNT(*) FROM producttb WHERE id = %s", (product_id,))
        exists = cursor.fetchone()[0] > 0

        if exists:
            flash("Product ID already exists. Please choose a different ID.", "warning")
        else:
            cursor.execute("""
                INSERT INTO producttb 
                (id, product_name, product_price, product_image, category, qyt, spec1, spec2, spec3, spec4, spec5) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (product_id, product_name, product_price, image_path, category, qyt, spec1, spec2, spec3, spec4, spec5))
            con.commit()
            flash("Product added successfully!", "success")

        cursor.close()
        con.close()
    except mysql.connector.Error as err:
        flash(f"Error adding product: {err}", "error")
        return redirect(url_for('view_products'))

    return redirect(url_for('view_products'))
    

#<================================================>
# UPDATE PRODUCT
@app.route('/products/update/<int:id>', methods=['POST'])
def update_product(id):

    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    product_name = request.form.get('product_name')
    product_price = request.form.get('product_price')
    category = request.form.get('category')
    qyt = request.form.get('qyt')
    spec1 = request.form.get('spec1')
    spec2 = request.form.get('spec2')
    spec3 = request.form.get('spec3')
    spec4 = request.form.get('spec4')
    spec5 = request.form.get('spec5')

    product_image = request.files.get('product_image')
    if product_image and allowed_file(product_image.filename):
        filename = secure_filename(product_image.filename)
        if not os.path.exists(UPLOAD_FOLDER):
            os.makedirs(UPLOAD_FOLDER) 
        image_path = os.path.join(UPLOAD_FOLDER, filename)
        product_image.save(image_path)
    else:
        image_path = None

    con = get_db_connection()
    if con is None:
        flash("Failed to connect to the database", "error")
        return redirect(url_for('view_products'))

    try:
        cursor = con.cursor()

        if image_path:
            cursor.execute("""
                UPDATE producttb
                SET product_name = %s, product_price = %s, product_image = %s, category = %s, qyt = %s, 
                    spec1 = %s, spec2 = %s, spec3 = %s, spec4 = %s, spec5 = %s
                WHERE id = %s
            """, (product_name, product_price, image_path, category, qyt, spec1, spec2, spec3, spec4, spec5, id))
        else:
            cursor.execute("""
                UPDATE producttb
                SET product_name = %s, product_price = %s, category = %s, qyt = %s, 
                    spec1 = %s, spec2 = %s, spec3 = %s, spec4 = %s, spec5 = %s
                WHERE id = %s
            """, (product_name, product_price, category, qyt, spec1, spec2, spec3, spec4, spec5, id))

        con.commit()
        cursor.close()
        con.close()
        flash("Product updated successfully!", "success")
        
    except mysql.connector.Error as err:
        flash(f"Error updating product: {err}", "error")
    
    return redirect(url_for('view_products'))

    
#<================================================>
# DELETE PRODUCT 
@app.route('/products/delete/<int:id>', methods=['POST'])
def delete_product(id):
    
    if 'admin_logged_in' in session:
     session.get('admin_email')
    else:
     flash('You need to log in first!', 'warning')
     return redirect(url_for('admin_login'))
    
    con = get_db_connection()
    if con is None:
        flash("Failed to connect to the database", "error")
        return redirect(url_for('view_products'))
    try:
        cursor = con.cursor()
        cursor.execute("DELETE FROM producttb WHERE id = %s", (id,))
        con.commit()
        cursor.close()
        con.close()
        flash("Product deleted successfully!", "success")
    except mysql.connector.Error as err:
        flash(f"Error deleting product: {err}", "error")
    return redirect(url_for('view_products'))

#<================================================>

if __name__ == '__main__':
    app.run(debug=True)
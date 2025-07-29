import os
import uuid
from flask import render_template, url_for, flash, redirect, request, current_app
from app import app, db, bcrypt
from models import User, Recipe, Ingredient, Step, Rating, Comment
from forms import RegistrationForm, LoginForm, RecipeForm, RatingForm, CommentForm, SearchForm
from flask_login import login_user, current_user, logout_user, login_required
from werkzeug.utils import secure_filename

def save_picture(form_picture):
    random_hex = uuid.uuid4().hex
    _, f_ext = os.path.splitext(form_picture.filename)
    picture_fn = random_hex + f_ext
    picture_path = os.path.join(current_app.root_path, 'static/uploads', picture_fn)
    form_picture.save(picture_path)
    return picture_fn

@app.route("/")
@app.route("/home")
def home():
    recipes = Recipe.query.order_by(Recipe.date_posted.desc()).all()
    return render_template('index.html', recipes=recipes)

@app.route("/register", methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    form = RegistrationForm()
    if form.validate_on_submit():
        hashed_password = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
        user = User(username=form.username.data, email=form.email.data, password_hash=hashed_password)
        db.session.add(user)
        db.session.commit()
        flash('Your account has been created! You are now able to log in', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', title='Register', form=form)

@app.route("/login", methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and bcrypt.check_password_hash(user.password_hash, form.password.data):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('home'))
        else:
            flash('Login Unsuccessful. Please check email and password', 'danger')
    return render_template('login.html', title='Login', form=form)

@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route("/recipe/new", methods=['GET', 'POST'])
@login_required
def new_recipe():
    form = RecipeForm()
    if form.validate_on_submit():
        image_filename = None
        if form.image.data:
            image_filename = save_picture(form.image.data)
        recipe = Recipe(title=form.title.data,
                        description=form.description.data,
                        image_filename=image_filename,
                        author=current_user)
        db.session.add(recipe)
        db.session.commit()

        ingredients_list = [ing.strip() for ing in form.ingredients.data.split('\n') if ing.strip()]
        for ing_name in ingredients_list:
            ingredient = Ingredient(name=ing_name, recipe=recipe)
            db.session.add(ingredient)

        steps_list = [step.strip() for step in form.steps.data.split('\n') if step.strip()]
        for step_desc in steps_list:
            step = Step(description=step_desc, recipe=recipe)
            db.session.add(step)

        db.session.commit()
        flash('Your recipe has been created!', 'success')
        return redirect(url_for('home'))
    return render_template('add_recipe.html', title='New Recipe', form=form, legend='New Recipe')

@app.route("/recipe/<int:recipe_id>")
def recipe(recipe_id):
    recipe = Recipe.query.get_or_404(recipe_id)
    rating_form = RatingForm()
    comment_form = CommentForm()
    avg_rating = db.session.query(db.func.avg(Rating.score)).filter_by(recipe_id=recipe.id).scalar()
    if avg_rating is None:
        avg_rating = 0
    return render_template('recipe_detail.html', title=recipe.title, recipe=recipe,
                           rating_form=rating_form, comment_form=comment_form, avg_rating=round(avg_rating, 1))

@app.route("/recipe/<int:recipe_id>/rate", methods=['POST'])
@login_required
def rate_recipe(recipe_id):
    recipe = Recipe.query.get_or_404(recipe_id)
    form = RatingForm()
    if form.validate_on_submit():
        existing_rating = Rating.query.filter_by(user_id=current_user.id, recipe_id=recipe.id).first()
        if existing_rating:
            existing_rating.score = form.score.data
            flash('Your rating has been updated!', 'info')
        else:
            rating = Rating(score=form.score.data, user=current_user, recipe=recipe)
            db.session.add(rating)
            flash('Your rating has been added!', 'success')
        db.session.commit()
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"Error in {field}: {error}", 'danger')
    return redirect(url_for('recipe', recipe_id=recipe.id))

@app.route("/recipe/<int:recipe_id>/comment", methods=['POST'])
@login_required
def comment_recipe(recipe_id):
    recipe = Recipe.query.get_or_404(recipe_id)
    form = CommentForm()
    if form.validate_on_submit():
        comment = Comment(text=form.text.data, user=current_user, recipe=recipe)
        db.session.add(comment)
        db.session.commit()
        flash('Your comment has been added!', 'success')
    else:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"Error in {field}: {error}", 'danger')
    return redirect(url_for('recipe', recipe_id=recipe.id))

@app.route("/search", methods=['GET', 'POST'])
def search():
    form = SearchForm()
    recipes = []
    if form.validate_on_submit():
        query = form.query.data
        recipes = Recipe.query.filter(
            (Recipe.title.ilike(f'%{query}%')) |
            (Recipe.ingredients.any(Ingredient.name.ilike(f'%{query}%')))
        ).all()
        if not recipes:
            flash('No recipes found matching your search.', 'info')
    elif request.method == 'GET' and 'query' in request.args:
        query = request.args.get('query')
        form.query.data = query
        recipes = Recipe.query.filter(
            (Recipe.title.ilike(f'%{query}%')) |
            (Recipe.ingredients.any(Ingredient.name.ilike(f'%{query}%')))
        ).all()
        if not recipes:
            flash('No recipes found matching your search.', 'info')
    return render_template('search_results.html', title='Search Results', recipes=recipes, form=form)

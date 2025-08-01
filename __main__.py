from flask import Flask, redirect, url_for, request, render_template, session, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from googletrans import Translator
from models import db, User, TranslationHistory
import os
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# Inicializar o aplicativo Flask
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///translator.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Inicializar o banco de dados
db.init_app(app)

# Inicializar o gerenciador de login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Inicializar o tradutor
translator = Translator()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

@app.route('/', methods=['POST'])
def index_post():
    original_text = request.form["text"]
    target_language = request.form["language"]
    
    try:
        # Traduzir o texto
        translation = translator.translate(text=original_text, src="auto", dest=target_language)
        translated_text = translation.text
        source_language = translation.src
        
        # Salvar no histórico se o usuário estiver logado
        if current_user.is_authenticated:
            translation_history = TranslationHistory(
                original_text=original_text,
                translated_text=translated_text,
                source_language=source_language,
                target_language=target_language,
                user_id=current_user.id
            )
            db.session.add(translation_history)
            db.session.commit()
        
        result = render_template(
            'index.html',
            translated_text=translated_text,
            original_text=original_text,
            target_language=target_language
        )
    except Exception as e:
        result = render_template(
            'index.html',
            translated_text=f"Erro ao traduzir: {str(e)}",
            original_text=original_text,
            target_language=target_language
        )

    return result

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        else:
            return render_template('login.html', error='Nome de usuário ou senha incorretos')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Verificar se as senhas coincidem
        if password != confirm_password:
            return render_template('register.html', error='As senhas não coincidem')
        
        # Verificar se o usuário já existe
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            return render_template('register.html', error='Nome de usuário já existe')
        
        # Verificar se o email já existe
        existing_email = User.query.filter_by(email=email).first()
        if existing_email:
            return render_template('register.html', error='Email já está em uso')
        
        # Criar novo usuário
        new_user = User(
            username=username,
            email=email,
            password=generate_password_hash(password)
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        # Fazer login com o novo usuário
        login_user(new_user)
        return redirect(url_for('index'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/history')
@login_required
def history():
    filter_language = request.args.get('target_language', '')
    search_text = request.args.get('search_text', '')
    
    query = TranslationHistory.query.filter_by(user_id=current_user.id)
    
    if filter_language:
        query = query.filter_by(target_language=filter_language)
    
    if search_text:
        query = query.filter(
            (TranslationHistory.original_text.contains(search_text)) | 
            (TranslationHistory.translated_text.contains(search_text))
        )
    
    translations = query.order_by(TranslationHistory.created_at.desc()).all()
    
    return render_template(
        'history.html', 
        translations=translations, 
        filter_language=filter_language,
        search_text=search_text
    )

@app.route('/reuse/<int:translation_id>')
@login_required
def reuse_translation(translation_id):
    translation = TranslationHistory.query.filter_by(id=translation_id, user_id=current_user.id).first_or_404()
    
    return render_template(
        'index.html',
        original_text=translation.original_text,
        translated_text=translation.translated_text,
        target_language=translation.target_language
    )

# Criar o banco de dados se não existir
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(host='0.0.0.0', debug=True)


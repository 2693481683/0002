from flask import Blueprint

bp = Blueprint('violation', __name__)

from app.violation import routes

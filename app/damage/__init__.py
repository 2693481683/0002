from flask import Blueprint

bp = Blueprint('damage', __name__)

from app.damage import routes

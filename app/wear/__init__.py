from flask import Blueprint

bp = Blueprint('wear', __name__)

from app.wear import routes

from flask import Blueprint

bp = Blueprint('dormitory', __name__)

from app.dormitory import routes

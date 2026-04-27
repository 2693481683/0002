from flask import Blueprint

bp = Blueprint('residence', __name__)

from app.residence import routes

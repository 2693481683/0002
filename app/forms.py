from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField, TextAreaField, SelectField, IntegerField, FloatField, DateField, FileField
from wtforms.validators import DataRequired, Length, Email, EqualTo, ValidationError, Optional, NumberRange
from app.models import User, Building, EquipmentCategory, DormRoom


class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=2, max=64)])
    password = PasswordField('密码', validators=[DataRequired()])
    remember_me = BooleanField('记住我')
    submit = SubmitField('登录')


class RegistrationForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=2, max=64)])
    name = StringField('姓名', validators=[DataRequired(), Length(min=2, max=64)])
    role = SelectField('角色', choices=[('student', '学生'), ('repairer', '维修员'), ('admin', '管理员')], validators=[DataRequired()])
    phone = StringField('电话', validators=[Optional(), Length(max=20)])
    email = StringField('邮箱', validators=[Optional(), Email()])
    building = SelectField('楼栋', choices=[], validators=[Optional()])
    password = PasswordField('密码', validators=[DataRequired(), Length(min=6)])
    password2 = PasswordField('确认密码', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('注册')

    def __init__(self, *args, **kwargs):
        super(RegistrationForm, self).__init__(*args, **kwargs)
        self.building.choices = [('', '请选择')] + [(b.name, b.name) for b in Building.query.all()]

    def validate_username(self, username):
        user = User.query.filter_by(username=username.data).first()
        if user:
            raise ValidationError('用户名已被使用')


class PurchaseRequestForm(FlaskForm):
    title = StringField('申请标题', validators=[DataRequired(), Length(max=200)])
    building_id = SelectField('申请楼栋', coerce=int, validators=[DataRequired()])
    description = TextAreaField('申请说明', validators=[Optional()])
    submit = SubmitField('提交申请')

    def __init__(self, *args, **kwargs):
        super(PurchaseRequestForm, self).__init__(*args, **kwargs)
        self.building_id.choices = [(b.id, b.name) for b in Building.query.all()]


class PurchaseItemForm(FlaskForm):
    name = StringField('物品名称', validators=[DataRequired(), Length(max=100)])
    category_id = SelectField('设备分类', coerce=int, validators=[Optional()])
    specification = StringField('规格型号', validators=[Optional(), Length(max=200)])
    quantity = IntegerField('数量', validators=[DataRequired(), NumberRange(min=1)])
    unit_price = FloatField('单价', validators=[DataRequired(), NumberRange(min=0)])
    submit = SubmitField('添加物品')

    def __init__(self, *args, **kwargs):
        super(PurchaseItemForm, self).__init__(*args, **kwargs)
        self.category_id.choices = [('', '请选择')] + [(c.id, c.name) for c in EquipmentCategory.query.all()]


class AssetForm(FlaskForm):
    asset_code = StringField('资产编号', validators=[DataRequired(), Length(max=50)])
    name = StringField('资产名称', validators=[DataRequired(), Length(max=100)])
    category_id = SelectField('设备分类', coerce=int, validators=[DataRequired()])
    building_id = SelectField('所在楼栋', coerce=int, validators=[Optional()])
    room_id = SelectField('所在房间', coerce=int, validators=[Optional()])
    model = StringField('型号', validators=[Optional(), Length(max=100)])
    serial_number = StringField('序列号', validators=[Optional(), Length(max=100)])
    purchase_date = DateField('购买日期', validators=[Optional()])
    purchase_price = FloatField('购买价格', validators=[Optional(), NumberRange(min=0)])
    status = SelectField('状态', choices=[('normal', '正常'), ('maintenance', '维修中'), ('broken', '损坏'), ('scrapped', '已报废')], default='normal')
    condition = SelectField('新旧程度', choices=[('new', '全新'), ('good', '良好'), ('fair', '一般'), ('poor', '较差')], default='good')
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(AssetForm, self).__init__(*args, **kwargs)
        self.category_id.choices = [(c.id, c.name) for c in EquipmentCategory.query.all()]
        self.building_id.choices = [('', '请选择')] + [(b.id, b.name) for b in Building.query.all()]
        self.room_id.choices = [('', '请选择')] + [(r.id, f"{r.building.name}-{r.room_number}") for r in DormRoom.query.all()]


class RepairRequestForm(FlaskForm):
    title = StringField('报修标题', validators=[DataRequired(), Length(max=200)])
    asset_id = SelectField('报修设备', coerce=int, validators=[Optional()])
    room_id = SelectField('所在房间', coerce=int, validators=[Optional()])
    description = TextAreaField('故障描述', validators=[DataRequired()])
    urgency = SelectField('紧急程度', choices=[('low', '低'), ('normal', '一般'), ('high', '高'), ('urgent', '紧急')], default='normal')
    submit = SubmitField('提交报修')

    def __init__(self, *args, **kwargs):
        super(RepairRequestForm, self).__init__(*args, **kwargs)
        self.asset_id.choices = [('', '请选择')] + [(a.id, f"{a.asset_code} - {a.name}") for a in Asset.query.filter(Asset.status != 'scrapped').all()]
        self.room_id.choices = [('', '请选择')] + [(r.id, f"{r.building.name}-{r.room_number}") for r in DormRoom.query.all()]


class DormAssignmentForm(FlaskForm):
    student_id = SelectField('学生', coerce=int, validators=[DataRequired()])
    room_id = SelectField('房间', coerce=int, validators=[DataRequired()])
    check_in_date = DateField('入住日期', validators=[Optional()])
    submit = SubmitField('分配')

    def __init__(self, *args, **kwargs):
        super(DormAssignmentForm, self).__init__(*args, **kwargs)
        self.student_id.choices = [(s.id, f"{s.username} - {s.name}") for s in User.query.filter_by(role='student').all()]
        self.room_id.choices = [(r.id, f"{r.building.name}-{r.room_number} (剩余: {r.capacity - r.current_occupancy})") for r in DormRoom.query.filter(DormRoom.current_occupancy < DormRoom.capacity).all()]


class BorrowRequestForm(FlaskForm):
    asset_id = SelectField('借用设备', coerce=int, validators=[DataRequired()])
    purpose = StringField('借用用途', validators=[DataRequired(), Length(max=200)])
    borrow_date = DateField('借用日期', validators=[DataRequired()])
    expected_return_date = DateField('预计归还日期', validators=[DataRequired()])
    submit = SubmitField('提交申请')

    def __init__(self, *args, **kwargs):
        super(BorrowRequestForm, self).__init__(*args, **kwargs)
        self.asset_id.choices = [(a.id, f"{a.asset_code} - {a.name}") for a in Asset.query.filter(Asset.status == 'normal').all()]


class ScrapRequestForm(FlaskForm):
    asset_id = SelectField('报废资产', coerce=int, validators=[DataRequired()])
    reason = TextAreaField('报废原因', validators=[DataRequired()])
    scrap_value = FloatField('残值', validators=[Optional(), NumberRange(min=0)])
    submit = SubmitField('提交申请')

    def __init__(self, *args, **kwargs):
        super(ScrapRequestForm, self).__init__(*args, **kwargs)
        self.asset_id.choices = [(a.id, f"{a.asset_code} - {a.name}") for a in Asset.query.filter(Asset.status.notin_(['scrapped'])).all()]


class StockTakingForm(FlaskForm):
    name = StringField('盘点名称', validators=[DataRequired(), Length(max=200)])
    building_id = SelectField('盘点楼栋', coerce=int, validators=[Optional()])
    category_id = SelectField('资产分类', coerce=int, validators=[Optional()])
    start_date = DateField('开始日期', validators=[Optional()])
    submit = SubmitField('创建盘点')

    def __init__(self, *args, **kwargs):
        super(StockTakingForm, self).__init__(*args, **kwargs)
        self.building_id.choices = [('', '全部楼栋')] + [(b.id, b.name) for b in Building.query.all()]
        self.category_id.choices = [('', '全部分类')] + [(c.id, c.name) for c in EquipmentCategory.query.all()]


class InspectionPlanForm(FlaskForm):
    name = StringField('计划名称', validators=[DataRequired(), Length(max=200)])
    category_id = SelectField('设备分类', coerce=int, validators=[Optional()])
    building_id = SelectField('所属楼栋', coerce=int, validators=[Optional()])
    cycle_days = IntegerField('巡检周期（天）', validators=[DataRequired(), NumberRange(min=1)], default=30)
    description = TextAreaField('计划说明', validators=[Optional()])
    submit = SubmitField('保存计划')

    def __init__(self, *args, **kwargs):
        super(InspectionPlanForm, self).__init__(*args, **kwargs)
        self.category_id.choices = [('', '全部分类')] + [(c.id, c.name) for c in EquipmentCategory.query.all()]
        self.building_id.choices = [('', '全部楼栋')] + [(b.id, b.name) for b in Building.query.all()]


class InspectionForm(FlaskForm):
    asset_id = SelectField('巡检资产', coerce=int, validators=[DataRequired()])
    inspection_date = DateField('巡检日期', validators=[DataRequired()])
    running_status = SelectField('运行状态', choices=[('normal', '正常'), ('abnormal', '异常'), ('stopped', '停机')], default='normal')
    condition = SelectField('设备状况', choices=[('good', '良好'), ('fair', '一般'), ('poor', '较差')], default='good')
    abnormality = TextAreaField('异常情况', validators=[Optional()])
    repair_needed = BooleanField('需要维修')
    next_inspection_date = DateField('下次巡检日期', validators=[Optional()])
    remarks = TextAreaField('备注', validators=[Optional()])
    submit = SubmitField('提交巡检记录')

    def __init__(self, *args, **kwargs):
        super(InspectionForm, self).__init__(*args, **kwargs)
        self.asset_id.choices = [(a.id, f"{a.asset_code} - {a.name}") for a in Asset.query.filter(Asset.status != 'scrapped').all()]


class BudgetForm(FlaskForm):
    building_id = SelectField('楼栋', coerce=int, validators=[DataRequired()])
    year = IntegerField('年份', validators=[DataRequired(), NumberRange(min=2000, max=2100)])
    total_budget = FloatField('年度总预算', validators=[DataRequired(), NumberRange(min=0)])
    warning_threshold = FloatField('预警阈值（比例）', validators=[DataRequired(), NumberRange(min=0, max=1)], default=0.8)
    submit = SubmitField('保存预算')

    def __init__(self, *args, **kwargs):
        super(BudgetForm, self).__init__(*args, **kwargs)
        self.building_id.choices = [(b.id, b.name) for b in Building.query.all()]


class BuildingForm(FlaskForm):
    name = StringField('楼栋名称', validators=[DataRequired(), Length(max=50)])
    description = TextAreaField('描述', validators=[Optional(), Length(max=200)])
    total_rooms = IntegerField('房间总数', validators=[Optional(), NumberRange(min=0)], default=0)
    submit = SubmitField('保存')


class DormRoomForm(FlaskForm):
    room_number = StringField('房间号', validators=[DataRequired(), Length(max=20)])
    building_id = SelectField('楼栋', coerce=int, validators=[DataRequired()])
    floor = IntegerField('楼层', validators=[Optional()])
    capacity = IntegerField('可住人数', validators=[DataRequired(), NumberRange(min=1)], default=4)
    status = SelectField('状态', choices=[('available', '可用'), ('occupied', '已住满'), ('maintenance', '维修中')], default='available')
    submit = SubmitField('保存')

    def __init__(self, *args, **kwargs):
        super(DormRoomForm, self).__init__(*args, **kwargs)
        self.building_id.choices = [(b.id, b.name) for b in Building.query.all()]


class EquipmentCategoryForm(FlaskForm):
    name = StringField('分类名称', validators=[DataRequired(), Length(max=50)])
    description = TextAreaField('描述', validators=[Optional(), Length(max=200)])
    inspection_cycle_days = IntegerField('巡检周期（天）', validators=[Optional(), NumberRange(min=1)], default=365)
    expected_lifespan_years = IntegerField('预期使用年限', validators=[Optional(), NumberRange(min=1)], default=5)
    submit = SubmitField('保存')


class ProfileForm(FlaskForm):
    name = StringField('姓名', validators=[DataRequired(), Length(max=64)])
    phone = StringField('电话', validators=[Optional(), Length(max=20)])
    email = StringField('邮箱', validators=[Optional(), Email()])
    submit = SubmitField('保存')


class ChangePasswordForm(FlaskForm):
    old_password = PasswordField('原密码', validators=[DataRequired()])
    new_password = PasswordField('新密码', validators=[DataRequired(), Length(min=6)])
    new_password2 = PasswordField('确认新密码', validators=[DataRequired(), EqualTo('new_password')])
    submit = SubmitField('修改密码')

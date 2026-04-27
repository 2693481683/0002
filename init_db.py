from app import create_app, db
from app.models import User, Building, EquipmentCategory, DormRoom, Budget
from datetime import datetime

app = create_app()

with app.app_context():
    db.create_all()
    
    print('数据库表已创建')
    
    if User.query.filter_by(username='admin').first() is None:
        admin = User(
            username='admin',
            name='系统管理员',
            role='admin',
            phone='13800138000',
            email='admin@campus.edu'
        )
        admin.set_password('admin123')
        db.session.add(admin)
        print('管理员账号已创建: admin / admin123')
    
    if User.query.filter_by(username='student01').first() is None:
        student = User(
            username='student01',
            name='张三',
            role='student',
            phone='13900139001',
            email='student01@campus.edu',
            building='1号楼'
        )
        student.set_password('123456')
        db.session.add(student)
        print('学生账号已创建: student01 / 123456')
    
    if User.query.filter_by(username='repairer01').first() is None:
        repairer = User(
            username='repairer01',
            name='李工',
            role='repairer',
            phone='13700137001',
            email='repairer01@campus.edu'
        )
        repairer.set_password('123456')
        db.session.add(repairer)
        print('维修员账号已创建: repairer01 / 123456')
    
    if Building.query.filter_by(name='1号楼').first() is None:
        building1 = Building(
            name='1号楼',
            description='男生宿舍1号楼',
            total_rooms=40
        )
        db.session.add(building1)
        
        building2 = Building(
            name='2号楼',
            description='男生宿舍2号楼',
            total_rooms=40
        )
        db.session.add(building2)
        
        building3 = Building(
            name='3号楼',
            description='女生宿舍1号楼',
            total_rooms=40
        )
        db.session.add(building3)
        
        building4 = Building(
            name='4号楼',
            description='女生宿舍2号楼',
            total_rooms=40
        )
        db.session.add(building4)
        print('楼栋数据已初始化')
    
    if EquipmentCategory.query.filter_by(name='空调').first() is None:
        category1 = EquipmentCategory(
            name='空调',
            description='空调设备',
            inspection_cycle_days=180,
            expected_lifespan_years=8
        )
        db.session.add(category1)
        
        category2 = EquipmentCategory(
            name='热水器',
            description='电热水器',
            inspection_cycle_days=90,
            expected_lifespan_years=6
        )
        db.session.add(category2)
        
        category3 = EquipmentCategory(
            name='洗衣机',
            description='公共洗衣机',
            inspection_cycle_days=60,
            expected_lifespan_years=5
        )
        db.session.add(category3)
        
        category4 = EquipmentCategory(
            name='桌椅',
            description='桌椅家具',
            inspection_cycle_days=365,
            expected_lifespan_years=10
        )
        db.session.add(category4)
        
        category5 = EquipmentCategory(
            name='床铺',
            description='床架床垫',
            inspection_cycle_days=365,
            expected_lifespan_years=8
        )
        db.session.add(category5)
        
        category6 = EquipmentCategory(
            name='灯具',
            description='照明灯具',
            inspection_cycle_days=180,
            expected_lifespan_years=3
        )
        db.session.add(category6)
        
        category7 = EquipmentCategory(
            name='门禁设备',
            description='门锁门禁系统',
            inspection_cycle_days=90,
            expected_lifespan_years=5
        )
        db.session.add(category7)
        
        category8 = EquipmentCategory(
            name='消防设备',
            description='灭火器等消防设备',
            inspection_cycle_days=30,
            expected_lifespan_years=5
        )
        db.session.add(category8)
        print('设备分类数据已初始化')
    
    db.session.commit()
    
    building1 = Building.query.filter_by(name='1号楼').first()
    if building1 and DormRoom.query.filter_by(building_id=building1.id).first() is None:
        for floor in range(1, 6):
            for room_num in range(1, 9):
                room = DormRoom(
                    room_number=f'{floor}0{room_num}',
                    building_id=building1.id,
                    floor=floor,
                    capacity=4,
                    current_occupancy=0,
                    status='available'
                )
                db.session.add(room)
        db.session.commit()
        print('1号楼房间数据已初始化')
    
    current_year = datetime.now().year
    if building1 and Budget.query.filter_by(building_id=building1.id, year=current_year).first() is None:
        for building in Building.query.all():
            budget = Budget(
                building_id=building.id,
                year=current_year,
                total_budget=50000.00,
                used_budget=0.00,
                remaining_budget=50000.00,
                warning_threshold=0.8
            )
            db.session.add(budget)
        db.session.commit()
        print(f'{current_year}年度预算数据已初始化')
    
    print('数据库初始化完成！')
    print('\n测试账号:')
    print('  管理员: admin / admin123')
    print('  学生: student01 / 123456')
    print('  维修员: repairer01 / 123456')

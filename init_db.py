from app import create_app, db
from app.models import (
    User, Building, EquipmentCategory, DormRoom, Budget,
    DamageClassification, DamageType, DormViolationType,
    UtilityTariff, DepreciationRule, DormAssetStandard
)
from datetime import datetime, date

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
    
    if DamageClassification.query.first() is None:
        dc1 = DamageClassification(
            name='自然老化',
            code='AGING',
            liability_type='school',
            description='设备因正常使用和时间推移产生的自然损耗、老化',
            sort_order=1,
            is_active=True
        )
        db.session.add(dc1)
        
        dc2 = DamageClassification(
            name='人为损坏',
            code='HUMAN',
            liability_type='student',
            description='因学生不当操作、故意破坏等人为原因造成的损坏',
            sort_order=2,
            is_active=True
        )
        db.session.add(dc2)
        
        dc3 = DamageClassification(
            name='意外破损',
            code='ACCIDENT',
            liability_type='student',
            description='因意外事件造成的损坏，如摔倒碰撞等',
            sort_order=3,
            is_active=True
        )
        db.session.add(dc3)
        db.session.commit()
        print('损坏分类数据已初始化')
    
    if DamageType.query.first() is None:
        dt1 = DamageType(
            name='表面划痕',
            code='SCRATCH',
            description='设备表面有轻微划痕',
            severity='minor',
            default_repair_cost=50.00,
            default_compensation=100.00,
            sort_order=1,
            is_active=True
        )
        db.session.add(dt1)
        
        dt2 = DamageType(
            name='外壳变形',
            code='DENT',
            description='设备外壳有凹陷或变形',
            severity='medium',
            default_repair_cost=200.00,
            default_compensation=300.00,
            sort_order=2,
            is_active=True
        )
        db.session.add(dt2)
        
        dt3 = DamageType(
            name='功能故障',
            code='MALFUNCTION',
            description='设备无法正常使用或功能异常',
            severity='major',
            default_repair_cost=500.00,
            default_compensation=800.00,
            sort_order=3,
            is_active=True
        )
        db.session.add(dt3)
        
        dt4 = DamageType(
            name='完全损坏',
            code='DESTROYED',
            description='设备完全损坏无法修复',
            severity='critical',
            default_repair_cost=0.00,
            default_compensation=2000.00,
            sort_order=4,
            is_active=True
        )
        db.session.add(dt4)
        
        dt5 = DamageType(
            name='物品丢失',
            code='MISSING',
            description='设备或物品丢失',
            severity='critical',
            default_repair_cost=0.00,
            default_compensation=1500.00,
            sort_order=5,
            is_active=True
        )
        db.session.add(dt5)
        db.session.commit()
        print('损坏类型数据已初始化')
    
    if DormViolationType.query.first() is None:
        vt1 = DormViolationType(
            name='晚归/夜不归宿',
            code='LATE_RETURN',
            category='discipline',
            description='未在规定时间内返回宿舍',
            default_points=1,
            severity='minor',
            sort_order=1,
            is_active=True
        )
        db.session.add(vt1)
        
        vt2 = DormViolationType(
            name='使用违规电器',
            code='ILLEGAL_APPLIANCE',
            category='safety',
            description='在宿舍使用违规电器如热得快、电磁炉等',
            default_points=3,
            default_penalty=200.00,
            severity='major',
            requires_evidence=True,
            sort_order=2,
            is_active=True
        )
        db.session.add(vt2)
        
        vt3 = DormViolationType(
            name='宿舍卫生不合格',
            code='HYGIENE',
            category='hygiene',
            description='宿舍卫生检查不合格',
            default_points=1,
            severity='minor',
            sort_order=3,
            is_active=True
        )
        db.session.add(vt3)
        
        vt4 = DormViolationType(
            name='噪音扰民',
            code='NOISE',
            category='discipline',
            description='在休息时间制造噪音影响他人',
            default_points=1,
            severity='minor',
            sort_order=4,
            is_active=True
        )
        db.session.add(vt4)
        
        vt5 = DormViolationType(
            name='私接电源',
            code='ILLEGAL_WIRING',
            category='safety',
            description='在宿舍私接电源、乱拉电线',
            default_points=2,
            default_penalty=100.00,
            severity='medium',
            requires_evidence=True,
            sort_order=5,
            is_active=True
        )
        db.session.add(vt5)
        
        vt6 = DormViolationType(
            name='存放易燃物品',
            code='FLAMMABLE',
            category='safety',
            description='在宿舍存放易燃、易爆物品',
            default_points=5,
            default_penalty=500.00,
            severity='critical',
            requires_evidence=True,
            sort_order=6,
            is_active=True
        )
        db.session.add(vt6)
        
        vt7 = DormViolationType(
            name='酗酒滋事',
            code='DRUNK_DISORDER',
            category='discipline',
            description='在宿舍酗酒、滋事',
            default_points=3,
            severity='major',
            sort_order=7,
            is_active=True
        )
        db.session.add(vt7)
        
        vt8 = DormViolationType(
            name='打架斗殴',
            code='FIGHTING',
            category='discipline',
            description='在宿舍区域内发生打架斗殴',
            default_points=10,
            default_penalty=1000.00,
            severity='critical',
            sort_order=8,
            is_active=True
        )
        db.session.add(vt8)
        db.session.commit()
        print('违规类型数据已初始化')
    
    if UtilityTariff.query.first() is None:
        tariff1 = UtilityTariff(
            tariff_code='ELEC_STD',
            utility_type='electricity',
            unit_price=0.65,
            tier='standard',
            description='居民生活用电标准电价',
            effective_date=date(2024, 1, 1),
            is_active=True
        )
        db.session.add(tariff1)
        
        tariff2 = UtilityTariff(
            tariff_code='WATER_STD',
            utility_type='water',
            unit_price=2.80,
            tier='standard',
            description='居民生活用水标准水价',
            effective_date=date(2024, 1, 1),
            is_active=True
        )
        db.session.add(tariff2)
        db.session.commit()
        print('水电费率数据已初始化')
    
    if DepreciationRule.query.first() is None:
        ac_category = EquipmentCategory.query.filter_by(name='空调').first()
        furniture_category = EquipmentCategory.query.filter_by(name='桌椅').first()
        bed_category = EquipmentCategory.query.filter_by(name='床铺').first()
        
        dr1 = DepreciationRule(
            name='空调设备折旧规则',
            description='空调设备按月折旧',
            category_id=ac_category.id if ac_category else None,
            depreciation_method='straight_line',
            useful_life_months=96,
            residual_value_rate=0.05,
            monthly_depreciation_rate=(1 - 0.05) / 96 if ac_category else 0.0099,
            is_active=True,
            effective_date=date(2024, 1, 1)
        )
        db.session.add(dr1)
        
        dr2 = DepreciationRule(
            name='家具类折旧规则',
            description='桌椅、床铺等家具按月折旧',
            category_id=furniture_category.id if furniture_category else None,
            depreciation_method='straight_line',
            useful_life_months=120,
            residual_value_rate=0.05,
            monthly_depreciation_rate=(1 - 0.05) / 120 if furniture_category else 0.0079,
            is_active=True,
            effective_date=date(2024, 1, 1)
        )
        db.session.add(dr2)
        
        dr3 = DepreciationRule(
            name='通用设备折旧规则',
            description='适用于未明确分类的设备',
            category_id=None,
            depreciation_method='straight_line',
            useful_life_months=60,
            residual_value_rate=0.05,
            monthly_depreciation_rate=(1 - 0.05) / 60,
            is_active=True,
            effective_date=date(2024, 1, 1)
        )
        db.session.add(dr3)
        db.session.commit()
        print('折旧规则数据已初始化')
    
    if DormAssetStandard.query.first() is None:
        ds1 = DormAssetStandard(
            name='标准空调配置',
            description='每间宿舍配备1台空调',
            quantity_per_room=1,
            quantity_per_bed=0,
            is_active=True
        )
        db.session.add(ds1)
        
        ds2 = DormAssetStandard(
            name='标准床位配置',
            description='每人配备1套床架、床垫',
            quantity_per_room=0,
            quantity_per_bed=1,
            is_active=True
        )
        db.session.add(ds2)
        
        ds3 = DormAssetStandard(
            name='标准桌椅配置',
            description='每人配备1套桌椅',
            quantity_per_room=0,
            quantity_per_bed=1,
            is_active=True
        )
        db.session.add(ds3)
        
        ds4 = DormAssetStandard(
            name='标准衣柜配置',
            description='每人配备1个衣柜',
            quantity_per_room=0,
            quantity_per_bed=1,
            is_active=True
        )
        db.session.add(ds4)
        db.session.commit()
        print('宿舍资产标准数据已初始化')
    
    print('数据库初始化完成！')
    print('\n测试账号:')
    print('  管理员: admin / admin123')
    print('  学生: student01 / 123456')
    print('  维修员: repairer01 / 123456')

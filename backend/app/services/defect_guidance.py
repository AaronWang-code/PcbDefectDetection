"""Deterministic PCB defect guidance shared by detection and history reports."""


DEFECT_GUIDANCE = {
    "Missing_hole": {
        "class_name_cn": "缺孔",
        "priority": "高",
        "definition": "设计要求存在的通孔、定位孔或安装孔未形成或轮廓不完整。",
        "causes": ["钻孔程序或坐标错误", "钻头磨损、断针或排屑不良", "曝光/蚀刻导致孔位被铜覆盖"],
        "actions": ["核对钻孔文件与板号", "复查同批次孔位和钻机报警", "关键孔缺失时隔离并按工艺规范返修或报废"],
    },
    "Mouse_bite": {
        "class_name_cn": "鼠咬",
        "priority": "中",
        "definition": "导线或铜面边缘出现局部凹缺，形似被咬去一块。",
        "causes": ["干膜附着或曝光不均", "显影、蚀刻参数波动", "图形转移污染或局部机械损伤"],
        "actions": ["测量剩余线宽并与设计最小线宽比较", "复查曝光、显影和蚀刻均匀性", "对临界导线执行电气连续性复测"],
    },
    "Open_circuit": {
        "class_name_cn": "开路",
        "priority": "高",
        "definition": "本应连续的铜导线发生断裂或缩颈至无法保证电气连续性。",
        "causes": ["过蚀刻或铜箔划伤", "图形转移缺失、污染或针孔", "钻孔/层间互连不良", "热机械应力造成裂纹"],
        "actions": ["先做飞针或网络连续性确认", "显微镜复核断点和最小线宽", "追溯蚀刻、图形转移和层压参数；未经批准不得直接补线放行"],
    },
    "Short": {
        "class_name_cn": "短路",
        "priority": "高",
        "definition": "两个本应绝缘的导体被多余铜、桥连物或导电污染连接。",
        "causes": ["蚀刻不足或残铜桥连", "设计间距不足或底片缺陷", "焊膏偏移、锡桥或金属碎屑", "潮气和离子污染引发导电阳极丝"],
        "actions": ["断电并执行网络绝缘/短路测试", "显微镜定位桥连物并隔离同批次", "复查清洗、蚀刻、间距设计和异物控制"],
    },
    "Spur": {
        "class_name_cn": "毛刺",
        "priority": "中",
        "definition": "导线或铜面边缘向外伸出的细长铜尖或突起。",
        "causes": ["曝光边缘失真", "蚀刻液状态或喷淋不均", "干膜破损、底片划伤或颗粒污染"],
        "actions": ["测量毛刺与邻近导体的安全间距", "复查底片、干膜和蚀刻设备", "存在短路风险时隔离并按批准流程修整"],
    },
    "Spurious_copper": {
        "class_name_cn": "多余铜",
        "priority": "中",
        "definition": "设计图形之外残留的孤立铜点、铜块或不应存在的铜连接。",
        "causes": ["曝光遮挡或底片缺陷", "蚀刻不足", "干膜污染、气泡或局部附着异常"],
        "actions": ["与 Gerber/参考模板比对确认非设计铜", "检查与相邻网络的间距和绝缘", "追溯曝光洁净度、显影和蚀刻参数"],
    },
}


def guidance_for_defects(class_names) -> list[dict]:
    """Return stable, JSON-compatible guidance for unique model class names."""
    guidance = []
    for name in dict.fromkeys(class_names):
        item = DEFECT_GUIDANCE.get(name)
        if item:
            guidance.append({"class_name": name, **item})
    return guidance

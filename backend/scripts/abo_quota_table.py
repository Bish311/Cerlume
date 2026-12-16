QUOTA_GROUPS: dict[str, dict[str, int]] = {
    "fashion": {
        "SHOES": 45,
        "BOOT": 30,
        "SANDAL": 30,
        "HANDBAG": 35,
        "HAT": 25,
        "BACKPACK": 20,
        "WALLET": 15,
    },
    "stationery": {
        "OFFICE_PRODUCTS": 30,
        "WRITING_INSTRUMENT": 25,
        "STORAGE_BINDER": 15,
        "PAPER_PRODUCT": 10,
        "WRITING_BOARD": 10,
        "MARKING_PEN": 10,
    },
    "camping": {
        "TENT": 11,
        "SLEEPING_BAG": 9,
        "OUTDOOR_RECREATION_PRODUCT": 57,
    },
    "kitchen": {
        "KITCHEN": 50,
        "DRINKING_CUP": 30,
        "SAUTE_FRY_PAN": 20,
        "BAKING_PAN": 15,
        "KITCHEN_KNIFE": 15,
    },
    "electronics": {
        "CELLULAR_PHONE_CASE": 25,
        "HEADPHONES": 25,
        "SPEAKERS": 20,
        "KEYBOARDS": 15,
        "INPUT_MOUSE": 15,
        "COMPUTER_ADD_ON": 15,
        "CAMERA_TRIPOD": 15,
    },
    "toys": {
        "TOY_FIGURE": 37,
        "TOYS_AND_GAMES": 14,
        "PUZZLES": 7,
        "TOY_BUILDING_BLOCK": 5,
    },
}


def quota_types(groups: dict[str, dict[str, int]]) -> tuple[str, ...]:
    kinds: list[str] = []
    for quotas in groups.values():
        kinds.extend(quotas)
    return tuple(kinds)


WIDER_PRODUCT_TYPES = quota_types(QUOTA_GROUPS)

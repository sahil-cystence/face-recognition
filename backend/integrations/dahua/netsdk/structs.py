"""ctypes views of the NetSDK structures this project uses.

Offsets and sizes are what a compiler reports for Dahua's own dhnetsdk.h
(General_NetSDK_Eng_Win64_IS_V3.060.0000003.0.R.251128, x86-64). Only the fields we touch are
named; the gaps are padding. Run tests/netsdk_abi when adopting another SDK version.

Structures starting with `dwSize` are versioned: the SDK reads the caller's size. The three person
structures are not, and later SDK versions may be slightly longer, so they get SLACK zero bytes
and are only ever passed one at a time.
"""

import ctypes as c

SLACK = 4096


def _struct(name, size, slack=0, **fields):
    layout, position = [], 0
    for index, (field, (offset, ctype)) in enumerate(fields.items()):
        assert offset >= position, f"{name}.{field} overlaps the previous field"
        if offset > position:
            layout.append((f"_pad{index}", c.c_ubyte * (offset - position)))
        layout.append((field, ctype))
        position = offset + c.sizeof(ctype)
    assert position <= size, f"{name} is larger than declared"
    if size + slack > position:
        layout.append(("_tail", c.c_ubyte * (size + slack - position)))
    return type(name, (c.Structure,), {"_pack_": 1, "_fields_": layout, "SDK_SIZE": size})


def sized(struct_type, **values):
    """Instantiate a versioned structure with its dwSize set."""
    return struct_type(dwSize=c.sizeof(struct_type), **values)


I, P = c.c_int32, c.c_void_p


def text(length):
    return c.c_char * length


NET_TIME = _struct(
    "NET_TIME", 24, year=(0, I), month=(4, I), day=(8, I), hour=(12, I), minute=(16, I),
    second=(20, I),
)  # fmt: skip
NET_TIME_EX = _struct(
    "NET_TIME_EX", 36, year=(0, I), month=(4, I), day=(8, I), hour=(12, I), minute=(16, I),
    second=(20, I), millisecond=(24, I), utc=(28, c.c_uint32),
)  # fmt: skip

NET_DEVICEINFO_Ex = _struct(
    "NET_DEVICEINFO_Ex", 100, sSerialNumber=(0, text(48)), nDVRType=(60, I), nChanNum=(64, I),
    byLeftLogTimes=(69, c.c_ubyte), nLockLeftTime=(72, I),
)  # fmt: skip
NET_IN_LOGIN_WITH_HIGHLEVEL_SECURITY = _struct(
    "NET_IN_LOGIN_WITH_HIGHLEVEL_SECURITY", 288, dwSize=(0, I), szIP=(4, text(64)), nPort=(68, I),
    szUserName=(72, text(64)), szPassword=(136, text(64)), emSpecCap=(200, I),
    pCapParam=(208, P),
)  # fmt: skip
NET_OUT_LOGIN_WITH_HIGHLEVEL_SECURITY = _struct(
    "NET_OUT_LOGIN_WITH_HIGHLEVEL_SECURITY", 240, dwSize=(0, I),
    stuDeviceInfo=(4, NET_DEVICEINFO_Ex), nError=(104, I),
)  # fmt: skip

# --- Person, card and face services (second-generation access controllers) ----------------------
NET_ACCESS_USER_INFO = _struct(
    "NET_ACCESS_USER_INFO", 6840, SLACK, szUserID=(0, text(32)), szName=(32, text(32)),
    emUserType=(64, I), nUserStatus=(68, I), nUserTime=(72, I), szPsw=(108, text(64)),
    nDoorNum=(172, I), nDoors=(176, I * 32), nTimeSectionNum=(304, I),
    nTimeSectionNo=(308, I * 32), stuValidBeginTime=(952, NET_TIME),
    stuValidEndTime=(976, NET_TIME), emAuthority=(1136, I), bUseNameEx=(5392, I),
    szNameEx=(5396, text(128)),
)  # fmt: skip
NET_ACCESS_CARD_INFO = _struct(
    "NET_ACCESS_CARD_INFO", 4180, SLACK, szCardNo=(0, text(32)), szUserID=(32, text(32)),
    emType=(64, I), nCardStatus=(240, I),
)  # fmt: skip
NET_ACCESS_FACE_INFO = _struct(
    "NET_ACCESS_FACE_INFO", 43288, SLACK, szUserID=(0, text(32)), nFacePhoto=(41076, I),
    nInFacePhotoLen=(41080, I * 5), nOutFacePhotoLen=(41100, I * 5), pFacePhoto=(41120, P * 5),
)  # fmt: skip


def _insert_in(name):
    return _struct(name, 16, dwSize=(0, I), nInfoNum=(4, I), pInfo=(8, P))


def _result_out(name, size):
    return _struct(name, size, dwSize=(0, I), nMaxRetNum=(4, I), pFailCode=(8, P))


# Card and face insert/update share one layout: NET_{IN,OUT}_ACCESS_*_SERVICE_{INSERT,UPDATE}.
NET_IN_ACCESS_SERVICE_INSERT = _insert_in("NET_IN_ACCESS_SERVICE_INSERT")
NET_OUT_ACCESS_USER_SERVICE_INSERT = _result_out("NET_OUT_ACCESS_USER_SERVICE_INSERT", 16)
NET_OUT_ACCESS_DETAILED_INSERT = _result_out("NET_OUT_ACCESS_DETAILED_INSERT", 6160)

# User and face removal share one layout.
NET_IN_ACCESS_ID_REMOVE = _struct(
    "NET_IN_ACCESS_ID_REMOVE", 16012, dwSize=(0, I), nUserNum=(4, I), szUserID=(8, text(32)),
)  # fmt: skip
NET_OUT_ACCESS_ID_REMOVE = _result_out("NET_OUT_ACCESS_ID_REMOVE", 16)
NET_IN_ACCESS_CARD_SERVICE_REMOVE = _struct(
    "NET_IN_ACCESS_CARD_SERVICE_REMOVE", 3208, dwSize=(0, I), nCardNum=(4, I),
    szCardNo=(8, text(32)),
)  # fmt: skip
NET_OUT_ACCESS_CARD_SERVICE_REMOVE = _result_out("NET_OUT_ACCESS_CARD_SERVICE_REMOVE", 24)

# --- Unlock records ------------------------------------------------------------------------------
FIND_RECORD_ACCESSCTLCARDREC_CONDITION_EX = _struct(
    "FIND_RECORD_ACCESSCTLCARDREC_CONDITION_EX", 580, dwSize=(0, I), bTimeEnable=(40, I),
    stStartTime=(44, NET_TIME), stEndTime=(68, NET_TIME),
)  # fmt: skip
NET_IN_FIND_RECORD_PARAM = _struct(
    "NET_IN_FIND_RECORD_PARAM", 16, dwSize=(0, I), emType=(4, I), pQueryCondition=(8, P)
)
NET_OUT_FIND_RECORD_PARAM = _struct(
    "NET_OUT_FIND_RECORD_PARAM", 16, dwSize=(0, I), lFindeHandle=(8, c.c_int64)
)
NET_IN_FIND_NEXT_RECORD_PARAM = _struct(
    "NET_IN_FIND_NEXT_RECORD_PARAM", 24, dwSize=(0, I), lFindeHandle=(8, c.c_int64),
    nFileCount=(16, I),
)  # fmt: skip
NET_OUT_FIND_NEXT_RECORD_PARAM = _struct(
    "NET_OUT_FIND_NEXT_RECORD_PARAM", 24, dwSize=(0, I), pRecordList=(8, P),
    nMaxRecordNum=(16, I), nRetRecordNum=(20, I),
)  # fmt: skip
NET_RECORDSET_ACCESS_CTL_CARDREC = _struct(
    "NET_RECORDSET_ACCESS_CTL_CARDREC", 12672, dwSize=(0, I), nRecNo=(4, I),
    szCardNo=(8, text(32)), stuTime=(104, NET_TIME), bStatus=(128, I), emMethod=(132, I),
    nDoor=(136, I), szUserID=(140, text(32)), szReaderID=(436, text(32)), emCardType=(468, I),
    nErrorCode=(472, I), emAttendanceState=(608, I), emDirection=(612, I),
    szCardName=(664, text(64)), szSN=(728, text(32)), nCreateTimeRealUTC=(11672, c.c_uint32),
)  # fmt: skip

# --- Real-time event -----------------------------------------------------------------------------
ALARM_ACCESS_CTL_EVENT_INFO = _struct(
    "ALARM_ACCESS_CTL_EVENT_INFO", 13768, dwSize=(0, I), nDoor=(4, I), szDoorName=(8, text(128)),
    stuTime=(136, NET_TIME), emEventType=(160, I), bStatus=(164, I), emCardType=(168, I),
    emOpenMethod=(172, I), szCardNo=(176, text(32)), szReaderID=(272, text(32)),
    szUserID=(304, text(64)), nErrorCode=(624, I), nPunchingRecNo=(628, I), szSN=(640, text(32)),
    emAttendanceState=(672, I), szCardName=(1972, text(64)), bRealUTC=(2044, I),
    RealUTC=(2048, NET_TIME_EX), nBlockId=(2356, c.c_uint32),
)  # fmt: skip

# --- Constants from dhnetsdk.h -------------------------------------------------------------------
DH_ALARM_ACCESS_CTL_EVENT = 0x3181
NET_RECORD_ACCESSCTLCARDREC_EX = 16
EM_LOGIN_SPEC_CAP_TCP = 0

SERVICE_INSERT = 0
USER_SERVICE_REMOVE = 2
CARD_SERVICE_UPDATE, CARD_SERVICE_REMOVE = 2, 3
FACE_SERVICE_UPDATE, FACE_SERVICE_REMOVE = 2, 3

# NET_EM_FAILCODE values that need their own handling, and readable text for the likely ones.
NOT_THERE = {16, 22, 51}  # no record, unknown user ID, card does not exist
ALREADY_THERE = {18, 24, 53}  # record, photo or card number already exists
FAIL_CODES = {
    1: "unknown error",
    2: "invalid parameter",
    3: "invalid password",
    5: "invalid face data",
    6: "invalid card data",
    7: "invalid user data",
    11: "the device's storage limit is reached",
    12: "too many records in one request",
    16: "no such record",
    18: "the record already exists",
    20: "the person has the maximum number of cards",
    21: "the photo file is too large",
    22: "unknown user ID",
    23: "no facial features could be extracted from the photo",
    24: "the photo already exists",
    25: "the maximum number of photos is reached",
    26: "unsupported photo format",
    28: "this face is already registered",
    32: "no face was found in the photo",
    33: "more than one face was found in the photo",
    34: "the photo could not be decoded",
    35: "the photo quality is too low",
    36: "the photo is not suitable for recognition",
    37: "the face is turned too far",
    38: "the face is too large or too small in the photo",
    39: "the photo is overexposed",
    40: "the photo is underexposed",
    41: "the lighting on the face is uneven",
    42: "low confidence that this is a face",
    43: "the face is badly aligned",
    44: "the face is partly covered or cut off",
    45: "the eyes are too close together in the photo; use a larger picture",
    51: "the card does not exist",
    52: "the user already exists",
    53: "the card number already exists",
}

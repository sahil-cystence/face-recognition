"""Unlock-method codes. NetSDK and CGI number them differently, so each has its own table.

NetSDK: NET_ACCESS_DOOROPEN_METHOD in dhnetsdk.h.
CGI: HTTP API specification 3.26, section 12.1.9, event field "Method".
Codes not listed (remote unlock, exit button, key, fingerprint, temporary code, visitor QR, ...)
are AuthMethod.OTHER and never count as attendance.
"""

from .base import AuthMethod

F, C, P, M = AuthMethod.FACE, AuthMethod.CARD, AuthMethod.PIN, AuthMethod.MIXED

NETSDK_METHODS = {
    1: P,  # password only
    2: C,  # card
    3: C,  # card, then password
    4: C,  # password, then card
    14: P,  # duress password: the person did authenticate
    16: F,  # face recognition
    21: P,  # custom password
    22: P,  # user ID and password
    23: F,  # face and password
    26: F,  # card and face
    27: M,  # face or password
    30: M,  # card or face
    33: F,  # card, face and password
    35: F,  # card, password and face
    37: M,  # card, face or password
}

CGI_METHODS = {
    0: P,  # password
    1: C,  # card
    2: C,  # card, then password
    3: C,  # password, then card
    13: P,  # duress password
    15: F,  # face recognition, local
    20: P,  # custom password
    21: P,  # user ID and password
    22: F,  # face and password
    25: F,  # card and face
    26: M,  # face or password
    29: M,  # card or face
    32: F,  # card, face and password
    36: M,  # card, face or password
}

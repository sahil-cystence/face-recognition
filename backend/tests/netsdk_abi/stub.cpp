// Stand-in for libdhnetsdk.so, compiled against Dahua's real dhnetsdk.h. It proves that the ctypes
// structures in integrations/dahua/netsdk match that header: whatever Python writes is read here
// through Dahua's own definitions, and the other way round. It does NOT emulate a device.
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>
#include "dhnetsdk.h"

static std::string seen;
static fMessCallBackEx1 on_message;
static LDWORD message_user;
static int pages;
static const LLONG HANDLE_ID = 0x1122334455LL;  // Wider than 32 bits, to catch truncation.

template <class... A> static void note(const char* format, A... args) {
    char line[512];
    snprintf(line, sizeof line, format, args...);
    seen += std::string(line) + "\n";
}
static NET_TIME at(int year, int month, int day, int hour, int minute, int second) {
    NET_TIME t = {};
    t.dwYear = year, t.dwMonth = month, t.dwDay = day;
    t.dwHour = hour, t.dwMinute = minute, t.dwSecond = second;
    return t;
}

extern "C" {
const char* stub_seen() { return seen.c_str(); }

BOOL CLIENT_InitEx(fDisConnect, LDWORD, LPNETSDK_INIT_PARAM) { return TRUE; }
void CLIENT_Cleanup() {}
DWORD CLIENT_GetSDKVersion() { return 42; }
DWORD CLIENT_GetLastError() { return 0x80000000u | 24; }
void CLIENT_SetConnectTime(int, int) {}
BOOL CLIENT_Logout(LLONG id) { return id == HANDLE_ID; }
BOOL CLIENT_StopListen(LLONG) { return TRUE; }
BOOL CLIENT_FindRecordClose(LLONG id) { return id == HANDLE_ID; }
void CLIENT_SetDVRMessCallBackEx1(fMessCallBackEx1 callback, LDWORD user) {
    on_message = callback, message_user = user;
}

LLONG CLIENT_LoginWithHighLevelSecurity(NET_IN_LOGIN_WITH_HIGHLEVEL_SECURITY* in,
                                        NET_OUT_LOGIN_WITH_HIGHLEVEL_SECURITY* out) {
    note("login size=%d ip=%s port=%d user=%s password=%s cap=%d", in->dwSize == sizeof *in,
         in->szIP, in->nPort, in->szUserName, in->szPassword, in->emSpecCap);
    if (out->dwSize != sizeof *out) return 0;
    strcpy((char*)out->stuDeviceInfo.sSerialNumber, "SERIAL-1");
    return HANDLE_ID;
}

BOOL CLIENT_QueryDeviceTime(LLONG, LPNET_TIME time, int) {
    *time = at(2026, 12, 23, 9, 30, 15);
    return TRUE;
}

BOOL CLIENT_OperateAccessUserService(LLONG, NET_EM_ACCESS_CTL_USER_SERVICE type, void* in, void* out,
                                     int) {
    if (type == NET_EM_ACCESS_CTL_USER_SERVICE_INSERT) {
        auto* request = (NET_IN_ACCESS_USER_SERVICE_INSERT*)in;
        auto* reply = (NET_OUT_ACCESS_USER_SERVICE_INSERT*)out;
        auto* user = request->pUserInfo;
        note("user size=%d/%d n=%d id=%s name=%s pin=%s doors=%d:%d periods=%d:%d valid=%d-%d type=%d "
             "ex=%d:%s", request->dwSize == sizeof *request, reply->dwSize == sizeof *reply,
             request->nInfoNum, user->szUserID, user->szName, user->szPsw, user->nDoorNum,
             user->nDoors[0], user->nTimeSectionNum, user->nTimeSectionNo[0],
             user->stuValidBeginTime.dwYear, user->stuValidEndTime.dwYear, user->emUserType,
             user->bUseNameEx, user->szNameEx);
        *reply->pFailCode = NET_EM_FAILCODE_NOERROR;
        return reply->nMaxRetNum == 1;
    }
    auto* request = (NET_IN_ACCESS_USER_SERVICE_REMOVE*)in;
    auto* reply = (NET_OUT_ACCESS_USER_SERVICE_REMOVE*)out;
    note("user-remove type=%d size=%d/%d n=%d id=%s", type, request->dwSize == sizeof *request,
         reply->dwSize == sizeof *reply, request->nUserNum, request->szUserID[0]);
    *reply->pFailCode = NET_EM_FAILCODE_INVALID_USERID;
    return FALSE;
}

BOOL CLIENT_OperateAccessCardService(LLONG, NET_EM_ACCESS_CTL_CARD_SERVICE type, void* in, void* out,
                                     int) {
    if (type == NET_EM_ACCESS_CTL_CARD_SERVICE_REMOVE) {
        auto* request = (NET_IN_ACCESS_CARD_SERVICE_REMOVE*)in;
        auto* reply = (NET_OUT_ACCESS_CARD_SERVICE_REMOVE*)out;
        note("card-remove size=%d/%d n=%d no=%s", request->dwSize == sizeof *request,
             reply->dwSize == sizeof *reply, request->nCardNum, request->szCardNo[0]);
        return TRUE;
    }
    // Insert and update use identical layouts; the first insert claims that the card exists.
    auto* request = (NET_IN_ACCESS_CARD_SERVICE_INSERT*)in;
    auto* reply = (NET_OUT_ACCESS_CARD_SERVICE_INSERT*)out;
    static_assert(sizeof *request == sizeof(NET_IN_ACCESS_CARD_SERVICE_UPDATE), "layout");
    static_assert(sizeof *reply == sizeof(NET_OUT_ACCESS_CARD_SERVICE_UPDATE), "layout");
    note("card type=%d size=%d/%d no=%s id=%s kind=%d", type, request->dwSize == sizeof *request,
         reply->dwSize == sizeof *reply, request->pCardInfo->szCardNo, request->pCardInfo->szUserID,
         request->pCardInfo->emType);
    if (type == NET_EM_ACCESS_CTL_CARD_SERVICE_UPDATE) return TRUE;
    *reply->pFailCode = NET_EM_FAILCODE_CARD_NUM_EXIST;
    return FALSE;
}

BOOL CLIENT_OperateAccessFaceService(LLONG, NET_EM_ACCESS_CTL_FACE_SERVICE type, void* in, void* out,
                                     int) {
    if (type == NET_EM_ACCESS_CTL_FACE_SERVICE_REMOVE) {
        auto* request = (NET_IN_ACCESS_FACE_SERVICE_REMOVE*)in;
        auto* reply = (NET_OUT_ACCESS_FACE_SERVICE_REMOVE*)out;
        note("face-remove size=%d/%d n=%d id=%s", request->dwSize == sizeof *request,
             reply->dwSize == sizeof *reply, request->nUserNum, request->szUserID[0]);
        return TRUE;
    }
    auto* request = (NET_IN_ACCESS_FACE_SERVICE_INSERT*)in;
    auto* reply = (NET_OUT_ACCESS_FACE_SERVICE_INSERT*)out;
    auto* face = request->pFaceInfo;
    unsigned sum = 0;
    for (int i = 0; i < face->nInFacePhotoLen[0]; i++) sum += (unsigned char)face->pFacePhoto[0][i];
    note("face type=%d size=%d/%d id=%s photos=%d length=%d/%d sum=%u", type,
         request->dwSize == sizeof *request, reply->dwSize == sizeof *reply, face->szUserID,
         face->nFacePhoto, face->nInFacePhotoLen[0], face->nOutFacePhotoLen[0], sum);
    *reply->pFailCode = NET_EM_FAILCODE_NO_FACE_DETECTED;
    return FALSE;
}

BOOL CLIENT_FindRecord(LLONG, NET_IN_FIND_RECORD_PARAM* in, NET_OUT_FIND_RECORD_PARAM* out, int) {
    auto* where = (FIND_RECORD_ACCESSCTLCARDREC_CONDITION_EX*)in->pQueryCondition;
    note("find size=%d/%d/%d type=%d by_time=%d by_card=%d from=%d-%d-%d %d:%d to=%d-%d-%d %d:%d",
         in->dwSize == sizeof *in, out->dwSize == sizeof *out, where->dwSize == sizeof *where,
         in->emType == NET_RECORD_ACCESSCTLCARDREC_EX, where->bTimeEnable, where->bCardNoEnable,
         where->stStartTime.dwYear, where->stStartTime.dwMonth, where->stStartTime.dwDay,
         where->stStartTime.dwHour, where->stStartTime.dwMinute, where->stEndTime.dwYear,
         where->stEndTime.dwMonth, where->stEndTime.dwDay, where->stEndTime.dwHour,
         where->stEndTime.dwMinute);
    out->lFindeHandle = HANDLE_ID;
    pages = 0;
    return TRUE;
}

BOOL CLIENT_FindNextRecord(NET_IN_FIND_NEXT_RECORD_PARAM* in, NET_OUT_FIND_NEXT_RECORD_PARAM* out,
                           int) {
    auto* records = (NET_RECORDSET_ACCESS_CTL_CARDREC*)out->pRecordList;
    if (in->lFindeHandle != HANDLE_ID || records[1].dwSize != sizeof *records) return FALSE;
    if (pages++) return FALSE;  // "No records" (error 24) ends the search.
    for (int i = 0; i < 2; i++) {
        auto& r = records[i];
        r.nRecNo = 100 + i, r.bStatus = i == 0, r.nDoor = i, r.nErrorCode = i ? 0x10 : 0;
        r.emMethod = i ? NET_ACCESS_DOOROPEN_METHOD_CARD : NET_ACCESS_DOOROPEN_METHOD_FACE_RECOGNITION;
        r.stuTime = at(2026, 12, 23, 9, 30, i);
        r.emAttendanceState = i ? NET_ATTENDANCESTATE_UNKNOWN : NET_ATTENDANCESTATE_SIGNOUT;
        r.emDirection = NET_ENUM_DIRECTION_ENTRY;
        strcpy(r.szUserID, "EMP-1"), strcpy(r.szCardNo, "FB66983B"), strcpy(r.szPwd, "SECRET");
        if (i) r.nCreateTimeRealUTC = 1766480000;
    }
    out->nRetRecordNum = 2;
    return TRUE;
}

BOOL CLIENT_StartListenEx(LLONG id) {
    std::thread([id] {  // Events arrive on an SDK thread, never on the caller's.
        ALARM_ACCESS_CTL_EVENT_INFO e = {};
        e.dwSize = sizeof e;
        e.bStatus = TRUE, e.emOpenMethod = NET_ACCESS_DOOROPEN_METHOD_USERID_AND_PWD;
        e.emEventType = NET_ACCESS_CTL_EVENT_EXIT, e.nPunchingRecNo = 77, e.nDoor = 3;
        e.stuTime = at(2020, 1, 1, 0, 0, 0), e.bRealUTC = TRUE;
        e.RealUTC.dwYear = 2026, e.RealUTC.dwMonth = 12, e.RealUTC.dwDay = 23;
        e.RealUTC.dwHour = 4, e.RealUTC.dwMinute = 30, e.RealUTC.dwSecond = 9;
        strcpy(e.szUserID, "EMP-1"), strcpy(e.szPwd, "SECRET");
        on_message(DH_ALARM_ACCESS_CTL_EVENT, id, (char*)&e, sizeof e, (char*)"", 0, FALSE, 0,
                   message_user);
    }).detach();
    return TRUE;
}
}

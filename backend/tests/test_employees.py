from apps.audit.models import AuditLog
from apps.employees.models import Department

from .support import APITest, make_device, make_employee

URL = "/api/v1/employees/"


class EmployeeTests(APITest):
    def test_create_update_and_audit(self):
        department = Department.objects.create(name="IT")
        created = self.assertStatus(
            self.client.post(
                URL, {"employee_code": "E1", "full_name": "Sara", "department": department.pk}
            ),
            201,
        )
        self.assertEqual(created["department_name"], "IT")
        updated = self.assertStatus(
            self.client.patch(f"{URL}{created['id']}/", {"phone": "123", "is_active": False}), 200
        )
        self.assertEqual((updated["phone"], updated["is_active"]), ("123", True))
        self.assertEqual(
            AuditLog.objects.get(action="employee.update").detail, {"fields": ["phone"]}
        )

    def test_codes_are_unique_and_device_safe(self):
        make_employee("E1")
        for code in ("E1", "has space", "x" * 31, "ä"):
            data = self.assertStatus(
                self.client.post(URL, {"employee_code": code, "full_name": "X"}), 400
            )
            self.assertEqual(data["code"], "validation_error")
            self.assertIn("employee_code", data["errors"])

    def test_search_filter_and_pagination(self):
        make_employee("E1", full_name="Sara Khan")
        make_employee("E2", full_name="Ali Raza", is_active=False)
        self.assertEqual(self.client.get(URL, {"search": "khan"}).data["count"], 1)
        self.assertEqual(self.client.get(URL, {"is_active": "false"}).data["count"], 1)
        page = self.client.get(URL, {"page_size": 1}).data
        self.assertEqual((page["count"], len(page["results"])), (2, 1))

    def test_deactivation_removes_the_person_from_devices(self):
        employee, device = make_employee(), make_device()
        with self.device_online() as adapter:
            self.client.post(f"/api/v1/devices/{device.pk}/users/", {"employee": employee.pk})
        self.assertIn("E1", adapter.people)
        with self.device_online(adapter):
            data = self.assertStatus(self.client.post(f"{URL}{employee.pk}/deactivate/"), 200)
        self.assertFalse(data["is_active"])
        self.assertEqual(adapter.people, {})
        self.assertEqual(employee.device_users.get().status, "removed")

    def test_renaming_updates_devices(self):
        employee, device = make_employee(), make_device()
        with self.device_online() as adapter:
            self.client.post(f"/api/v1/devices/{device.pk}/users/", {"employee": employee.pk})
        with self.device_online(adapter):
            self.client.patch(f"{URL}{employee.pk}/", {"full_name": "New Name"})
        self.assertEqual(adapter.people["E1"].name, "New Name")

    def test_department_in_use_cannot_be_deleted(self):
        department = Department.objects.create(name="IT")
        make_employee(department=department)
        data = self.assertStatus(self.client.delete(f"/api/v1/departments/{department.pk}/"), 409)
        self.assertEqual(data["code"], "conflict")
        self.assertFalse(AuditLog.objects.filter(action="department.delete").exists())

    def test_schedule_validation(self):
        url = "/api/v1/schedules/"
        base = {"name": "Day", "start_time": "09:00", "end_time": "17:00"}
        self.assertStatus(self.client.post(url, {**base, "work_days": [7]}), 400)
        self.assertStatus(self.client.post(url, {**base, "check_in_from": "08:00"}), 400)
        # SQLite has no integer limits of its own; it must refuse what PostgreSQL refuses.
        self.assertStatus(self.client.post(url, {**base, "late_grace_minutes": 40000}), 400)
        data = self.assertStatus(self.client.post(url, {**base, "work_days": [4, 0, 0]}), 201)
        self.assertEqual(data["work_days"], [0, 4])

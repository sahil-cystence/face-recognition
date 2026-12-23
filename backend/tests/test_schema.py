from cryptography.fernet import Fernet, InvalidToken
from django.test import TestCase, override_settings
from drf_spectacular.generators import SchemaGenerator

from apps.common import crypto

SECRET_FIELDS = {
    "password",
    "pin",
    "pin_encrypted",
    "password_encrypted",
    "image_encrypted",
    "jpeg",
}


class SchemaTests(TestCase):
    """The schema is the contract for the frontend developer, so its completeness is tested."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.schema = SchemaGenerator().get_schema(request=None, public=True)
        cls.operations = [
            (f"{method.upper()} {path}", operation)
            for path, item in cls.schema["paths"].items()
            for method, operation in item.items()
        ]

    def test_every_operation_is_documented(self):
        for name, operation in self.operations:
            with self.subTest(name):
                self.assertTrue(operation.get("summary"))
                self.assertEqual(len(operation["tags"]), 1)
                self.assertNotEqual(operation["tags"], ["v1"])
                success = [code for code in operation["responses"] if code.startswith("2")]
                self.assertEqual(len(success), 1)
                if success != ["204"]:
                    self.assertIn("content", operation["responses"][success[0]])
                if "/auth/log" not in name and "/auth/refresh" not in name:
                    self.assertTrue(operation["security"] and all(operation["security"]))
                    self.assertLessEqual({"401", "403"}, set(operation["responses"]))

    def test_no_response_contains_a_secret(self):
        schemas = self.schema["components"]["schemas"]

        def fields(schema, seen):
            if "$ref" in schema:
                name = schema["$ref"].rsplit("/", 1)[1]
                if name in seen:
                    return
                seen.add(name)
                schema = schemas[name]
            for field, value in schema.get("properties", {}).items():
                yield field
                yield from fields(value, seen)
            for part in [schema.get("items"), *schema.get("allOf", [])]:
                if part:
                    yield from fields(part, seen)

        for name, operation in self.operations:
            for response in operation["responses"].values():
                for content in response.get("content", {}).values():
                    leaked = SECRET_FIELDS & set(fields(content["schema"], set()))
                    self.assertFalse(leaked, name)

    def test_docs_pages_load(self):
        for path in ("schema", "docs", "redoc"):
            self.assertEqual(self.client.get(f"/api/{path}/").status_code, 200, path)


class EncryptionTests(TestCase):
    def tearDown(self):
        crypto._cipher.cache_clear()

    def test_key_rotation(self):
        old, new = Fernet.generate_key().decode(), Fernet.generate_key().decode()
        tokens = []
        for keys in ([old], [new, old]):
            with override_settings(FIELD_ENCRYPTION_KEYS=keys):
                crypto._cipher.cache_clear()
                tokens.append(crypto.encrypt("secret"))
                self.assertEqual(crypto.decrypt(tokens[0]), b"secret")
        with override_settings(FIELD_ENCRYPTION_KEYS=[new]):
            crypto._cipher.cache_clear()
            self.assertEqual(crypto.decrypt(tokens[1]), b"secret")
            with self.assertRaises(InvalidToken):
                crypto.decrypt(tokens[0])

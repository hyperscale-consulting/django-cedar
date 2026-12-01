"""Policies are parsed once and reused, not re-parsed on every authorize()."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock
from unittest.mock import patch

import cedarpy
import pytest
from django.core.exceptions import PermissionDenied

from django_cedar import authz as authz_module
from django_cedar.authz import Authz
from django_cedar.authz import ForbidPolicyError

PERMIT_ALL = "permit(principal, action, resource);"
UNPARSEABLE = "permit(principal, action, resource"


def _make_mock_user(pk: Any = 1):
    user = MagicMock()
    user.pk = pk
    user.is_authenticated = True
    user.is_staff = False
    user.is_superuser = False
    user.groups.all.return_value = []
    return user


@pytest.fixture(autouse=True)
def _fresh_parse_cache():
    authz_module._parsed_policies.cache_clear()
    yield
    authz_module._parsed_policies.cache_clear()


def test_policies_are_parsed_once_across_authorize_calls():
    real_from_str = cedarpy.PolicySet.from_str
    with patch.object(
        authz_module.PolicySet, "from_str", side_effect=real_from_str
    ) as from_str:
        for _ in range(3):
            # A fresh Authz per check, as create_authz() makes one per call.
            Authz(policies=PERMIT_ALL).authorize(_make_mock_user(), "Do", None)
    assert from_str.call_count == 1


def test_cedar_is_given_the_parsed_policy_set():
    with patch.object(
        authz_module, "is_authorized", wraps=cedarpy.is_authorized
    ) as is_authorized:
        Authz(policies=PERMIT_ALL).authorize(_make_mock_user(), "Do", None)
    policies = is_authorized.call_args.args[1]
    assert isinstance(policies, cedarpy.PolicySet)


def test_changed_policies_are_parsed_again():
    deny_all = "forbid(principal, action, resource);"
    Authz(policies=PERMIT_ALL).authorize(_make_mock_user(), "Do", None)
    with pytest.raises(PermissionDenied):
        Authz(policies=deny_all).authorize(_make_mock_user(), "Do", None)


def test_unparseable_policies_still_deny():
    with pytest.raises(PermissionDenied):
        Authz(policies=UNPARSEABLE, raise_on_forbid_error=False).authorize(
            _make_mock_user(), "Do", None
        )


def test_unparseable_policies_still_raise_when_forbid_errors_raise():
    with pytest.raises(ForbidPolicyError):
        Authz(policies=UNPARSEABLE, raise_on_forbid_error=True).authorize(
            _make_mock_user(), "Do", None
        )

"""Ishlab chiqish sozlamalari."""

from .base import *  # noqa: F403

DEBUG = env_bool("DEBUG", True)  # noqa: F405

if not ALLOWED_HOSTS:  # noqa: F405
    ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

"""WorkSure - Escrow Platform for Freelancers and Clients

This module applies a small runtime monkeypatch to Django's
`BaseContext.__copy__` to avoid a problematic copy of a `super()` object
that can cause template rendering errors in some environments.

The patch is intentionally minimal and only runs at import time.
"""

# Monkeypatch Django template BaseContext.__copy__ for safety
try:
	from django.template import context as _django_context
	def _worksure_basecontext_copy(self):
		# Create a new instance without calling __init__ (avoids required
		# constructor args like RequestContext(request)). Then copy instance
		# attributes so attributes like `template` and `render_context` are
		# preserved. We shallow-copy `dicts` to avoid shared mutation.
		duplicate = object.__new__(self.__class__)
		# shallow-copy __dict__ if available
		if hasattr(self, '__dict__'):
			duplicate.__dict__ = self.__dict__.copy()
		else:
			# fallback: copy known attributes
			for attr in ('template', 'template_name', 'render_context', 'autoescape', 'use_l10n', 'use_tz'):
				if hasattr(self, attr):
					setattr(duplicate, attr, getattr(self, attr))
		# ensure dicts is a shallow copy (not same list)
		if hasattr(self, 'dicts'):
			duplicate.dicts = self.dicts[:]
		return duplicate
	_django_context.BaseContext.__copy__ = _worksure_basecontext_copy
except Exception:
	# If Django isn't installed yet or import fails during tooling, skip patch.
	pass



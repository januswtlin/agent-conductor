test:
	@python3 -W error::ResourceWarning -m unittest discover -s dispatcher/tests -q

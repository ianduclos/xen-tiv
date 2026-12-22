"""Both directions of OSC under one set of settings, which can be changed while the program runs."""

from xen_tiv.osc_in import OscIn, PageLine
from xen_tiv.osc_out import OscOut
from xen_tiv.osc_settings import OscSettings


class OscLink:
    def __init__(self, page: PageLine, settings: OscSettings):
        self.page = page
        self.out: OscOut | None = None
        self.ears: OscIn | None = None
        self.problem = ""               # why nothing can be heard, if so
        self.apply(settings)

    def apply(self, settings: OscSettings) -> None:
        """Closes what is open and opens it again with these settings."""
        self.close()
        self.settings, self.problem = settings, ""
        if not settings.on:
            return
        self.out = OscOut((settings.send_host, settings.send_port), settings.root)
        host = "0.0.0.0" if settings.hear_network else "127.0.0.1"
        try:
            self.ears = OscIn(self.page, (host, settings.hear_port), settings.root)
        except OSError:
            self.problem = f"Port {settings.hear_port} is in use by another program, so nothing can be heard. Choose another."

    def close(self) -> None:
        if self.out:
            self.out.close()
        if self.ears:
            self.ears.close()
        self.out = self.ears = None

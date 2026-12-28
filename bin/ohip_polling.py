import import_declare_test

import sys

from splunklib import modularinput as smi
from ohip_polling_helper import stream_events, validate_input


class OHIP_POLLING(smi.Script):
    def __init__(self):
        super(OHIP_POLLING, self).__init__()

    def get_scheme(self):
        scheme = smi.Scheme('ohip_polling')
        scheme.description = 'Oracle OPERA Cloud - OHIP Business Events (Polling)'
        scheme.use_external_validation = True
        scheme.streaming_mode_xml = True
        scheme.use_single_instance = False

        scheme.add_argument(
            smi.Argument(
                'name',
                title='Name',
                description='Name',
                required_on_create=True
            )
        )
        scheme.add_argument(
            smi.Argument(
                'account',
                required_on_create=True,
            )
        )
        scheme.add_argument(
            smi.Argument(
                'ext_system_code',
                required_on_create=True,
            )
        )
        scheme.add_argument(
            smi.Argument(
                'hotel_ids',
                required_on_create=True,
            )
        )
        scheme.add_argument(
            smi.Argument(
                'max_requests_per_minute',
                required_on_create=True,
            )
        )
        scheme.add_argument(
            smi.Argument(
                'http_method',
                required_on_create=True,
            )
        )
        return scheme

    def validate_input(self, definition: smi.ValidationDefinition):
        return validate_input(definition)

    def stream_events(self, inputs: smi.InputDefinition, ew: smi.EventWriter):
        return stream_events(inputs, ew)


if __name__ == '__main__':
    exit_code = OHIP_POLLING().run(sys.argv)
    sys.exit(exit_code)
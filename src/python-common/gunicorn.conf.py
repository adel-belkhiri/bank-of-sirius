# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#      http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
import os
import sys

import tracing

APP_NAME = os.getenv('APP_NAME')
if not APP_NAME:
    sys.exit('Missing required environment variable: APP_NAME')

tracing.config = tracing.OpenTelemetryConfiguration(app_name=APP_NAME)

# By using APP_NAME we can share this gunicorn config file with all of
# the Python Flask services.
wsgi_app = f'{APP_NAME}:create_app()'

# By not using a typical logging.conf file to configure logging, we
# can dynamically set the logging format such that it will output
# trace ids when Open Telemetry is enabled.
logconfig_dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "bunyan": {
            '()': 'bunyan.BunyanFormatter'
        }
    },
    "handlers": {
        "console": {
            'class': 'logging.StreamHandler',
            'formatter': 'bunyan',
            'stream': 'ext://sys.stdout'
        },
        "file_log_handler": {
            'class' : 'logging.handlers.RotatingFileHandler',
            'formatter': 'bunyan',
            'filename' : '/var/run/log/xxx.log',
            'level'    : 'INFO',
            'maxBytes' : 10000,
            'backupCount': 10,
            'mode': 'a',
            'delay': 'True'
        },
    },
    "loggers": {
        "root": {
            'handlers': ['console']
        },
        'gunicorn.error': {
            'formatter': 'generic',
            'handlers': ['console'],
            'propagate': True,
            'qualname': 'gunicorn.error'
        },
        'frontend': {
            'formatter': 'generic',
            'handlers': ['console', 'file_log_handler'],
            'propagate': 0,
            'qualname': 'frontend'
        },
    }
}


def post_fork(server, worker):
    server.log.info("Worker spawned (pid: %s)", worker.pid)
    # Both UST and the batch exporter own threads. Initialize them after fork.
    tracing.config.setup_exporter()
    tracing.config.setup_logging()

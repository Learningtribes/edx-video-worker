"""worker.sh decides which queue the encode worker consumes; the publisher must write to the same one."""
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_quoted_yaml_values_do_not_reach_the_celery_command_line(tmp_path):
    """A quoted `celery_worker_queue` used to be passed with its quotes, giving a queue nobody publishes to."""
    config = tmp_path / 'instance_config.yaml'
    config.write_text('celery_worker_queue: "encode_worker"\ncelery_threads: 3\n')

    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    python = bin_dir / 'python'  # a wrapper, not a symlink: a venv is found next to the real executable
    python.write_text('#!/bin/sh\nexec {} "$@"\n'.format(sys.executable))
    python.chmod(0o755)
    celery = bin_dir / 'celery'
    celery.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGV_FILE"\n')
    celery.chmod(0o755)

    argv_file = tmp_path / 'argv.txt'
    result = subprocess.run(
        ['bash', os.path.join(REPO_ROOT, 'worker.sh')],
        capture_output=True, text=True,
        env={
            'PATH': '{}:/usr/bin:/bin'.format(bin_dir),
            'VEDA_ENCODE_WORKER_CFG': str(config),
            'ARGV_FILE': str(argv_file),
        },
    )

    assert result.returncode == 0, result.stderr
    argv = argv_file.read_text().split()
    assert argv[argv.index('-Q') + 1] == 'encode_worker'
    assert '--concurrency=3' in argv

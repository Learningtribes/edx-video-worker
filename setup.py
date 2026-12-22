
from setuptools import setup


def readme():
    with open('README.rst') as f:
        return f.read()


setup(
    name='edx-video-worker',
    version='1.0',
    description='Worker node for edx-video-pipeline',
    long_description=readme(),
    url='http://github.com/edx/edx-video-worker',
    author='',
    author_email='',
    license='',
    packages=['video_worker', 'chunkey'],
    package_data={
        '': ['*.txt', '*.rst', '*.yaml', '*.json'],
    },
    include_package_data=True,
    install_requires=[
        'boto3==1.42.97',
        'botocore==1.42.97',
        'requests==2.33.1',
        'celery==5.6.3',
        'PyYAML==6.0.3',
        'newrelic==14.1.0',
    ],
    zip_safe=False
)

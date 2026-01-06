from setuptools import setup
import os

DESCRIPTION=open('README.txt').read()

from src._version import version as VERSION
print ('version: ' + VERSION)

setup(
        name="ifwAux", 
        author="IfW KB-H",
        description='miscellaneous auxiliary functions',
        version=VERSION,
        long_description=DESCRIPTION,
        packages = ['ifwAux'],
        package_dir = {'ifwAux' : 'src'},
        package_data = { },
        include_package_data = False,
        install_requires = [],
)


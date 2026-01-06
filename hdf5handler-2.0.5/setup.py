from setuptools import setup
import os

DESCRIPTION=open('README.txt').read()

from src.hdf5handler._version import version as VERSION

setup(
        name="hdf5handler", 
        author="IfW KB-H",
        description='hdf5-data-interface',
        version=VERSION,
        long_description=DESCRIPTION,
        packages=['hdf5handler'],
        package_dir = {'hdf5handler' : 'src/hdf5handler'},
        package_data = {'hdf5handler' : ['config/*.txt']},
        include_package_data = True,
        install_requires = ['ifwAux', 'tables', 'importlib_resources', 'pandas'],
)


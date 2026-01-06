#!/usr/bin/env python

#
# prerequisite: install hdf5handler in virtual python environment
# 
# run with user privileges, NOT as root:
# 
# source /path_to_env/bin/activate # enter virtual environment 
#
# pip3 install packaging
# pip3 install /path_to/hdf5handler-1.2.7.tar.gz
#
# deactivate # leave virtual environment


from hdf5handler import hdf5

import subprocess               # required for execution of command line tool
from subprocess import PIPE     # required to catch messages from command line tool


import locale                               # required for encoding test output
Encoding = locale.getpreferredencoding()



def test_read_xlsx():

#
# firstly: download xlsx file via web-interface and store at accessible place
#
#
    
    test_file_xlsx = "xlsx_crs_tensile.xlsx"
    
#
# secondly: a temp-file directory with write privileges is required
#
        
    tmp_file_directory = "/tmp/"
    

#
# file name of freshly created hdf5-file
#

    hdf5_file = 'my_hdf5_file.hdf5'     # remark: if not found, the commandline-tool automatically adds .hdf5 extension
    
        
#
# the handler is necessary here in order to get info on the base directory
#
    
    HDF5 = hdf5.CLASS_hdf5_handler()
    
    base_dir = HDF5.getBaseDir()
    CL_tool = base_dir + 'any2hdf5.py'  # use command-line tool directly from installed module
    
    
#
# arguments
#       
#   -c target_filename : create hd5_file
#   -i input_filename  : xlsx_file
#   -f force (overwrite existing file) 
#   -A author ("automated" may be replaced by DESA - user
    
    args=['python', CL_tool, '-c', tmp_file_directory+hdf5_file, '-f', 
          '-i', test_file_xlsx, '-A', 'automated']
    res=subprocess.run(args,  shell=False, check=False, stdout=PIPE)
    lines=res.stdout.decode(encoding=Encoding).splitlines()
        
#
#   check output
#
        
    failed = False
    for line in lines:
        try:
            line.lower().index('error')
            failed = True
        except:
            pass
        
#
# replace printing to "console" by providing the info to user via web-interface
#

    if failed == True:
        print ( 'test failed for execution of command line tool')
        print (str(lines))
        return
                
        
#
# if successful, so far, read freshly generated hdf5-file
#
        
        
    res=HDF5.openFile(t_filename = tmp_file_directory+hdf5_file)
    if res.ok==False:
        print('ERROR: '+res.message)
        return
        
#
#   retrieve creep_rupture data (pandas data frame)
#
        
    object_cr_specimens = HDF5.getCreepRuptureSpecimens()
    if object_cr_specimens.ok == True:
        cr_PandasDataFrame = object_cr_specimens.data
        print ('no of records: '+str(len(cr_PandasDataFrame)))
    else:
        print ( object_cr_specimens.message )
        raise ValueError
        
    object_tensile_specimens = HDF5.getTensileSpecimens()
    if object_tensile_specimens.ok == True:
        tensile_PandasDataFrame = object_tensile_specimens.data
        print ('no of records: '+str(len(tensile_PandasDataFrame)))
    else:
        print ( object_tensile_specimens.message )
        

test_read_xlsx()

#!/usr/bin/env python

import unittest

from hdf5handler import hdf5 # perfom tests against installed module "hdf5handler"

class test_hdf5_io( unittest.TestCase ):


    def setUp( self ):
        
        
        self.test_file_xlsx = "../data/xlsx_testfile.xlsx"
        self.tmp_file_directory = "/tmp/"
        
        self.hdf5_testfile = self.tmp_file_directory + "test_hdf5_from_xlsx.hdf5"
        
        
        import locale
        self.encoding = locale.getpreferredencoding()

        self.HDFfile = None
        
        self.test_pandasDataFrame_creep_rupture_md5 = 'a25e3369fb9a94987f290ca9225a74a1'
        self.test_pandasDataFrame_tensile_md5       = '5ae01bb35abc87aba3a386a1eeb95574'

        
    def test_hdf5_io( self ):

        import hashlib as HL
        
        import subprocess
        from subprocess import PIPE
        
        
        #
        # the handler is necessary here in order to get info on the base directory
        #
        
        self.HDFfile = hdf5.CLASS_hdf5_handler()
        
        base_dir = self.HDFfile.getBaseDir()
        CL_tool = base_dir / 'any2hdf5.py'  # use command-line tool directly from installed module
        
        args=['python', CL_tool, '-c', self.hdf5_testfile, '-f', 
              '-i', self.test_file_xlsx, '-A', 'automated']
        res=subprocess.run(args,  shell=False, check=False, stdout=PIPE)
        lines=res.stdout.decode(encoding=self.encoding).splitlines()
        
        failed = False
        for line in lines:
            try:
                line.lower().index('error')
                failed = True
            except:
                pass
            
        if failed == True:
            print ( 'test failed for execution of command line tool')
            raise ValueError
            return
                
        
    #
    # if successful, so far, read freshly generated hdf5-file
    #
        
        
        res=self.HDFfile.openFile(t_filename = self.hdf5_testfile)
        if res.ok==False:
            print('ERROR: '+res.message)
            return
            
#
#   test if creep_rupture data ist read correctly
#
        
        hdf_file_object_cr_specimens = self.HDFfile.getCreepRuptureSpecimens()
        if hdf_file_object_cr_specimens.ok == True:
            self.cr_specimens_type_PandasDataFrame = hdf_file_object_cr_specimens.data
        else:
            print ( hdf_file_object_cr_specimens.message )
            raise ValueError

#       
#   test content of data frame
#            
        
        string_pandasDataFrame = self.cr_specimens_type_PandasDataFrame.to_string()
        test_pandasDataFrame_md5 = HL.md5(string_pandasDataFrame.encode()).hexdigest()
                
        if test_pandasDataFrame_md5 != self.test_pandasDataFrame_creep_rupture_md5:
            print ( 'test failed for contents of data frame')
            raise ValueError ( 'test failed for contents of data frame')
            
#
#   test if tensile data ist read correctly
#
        
        hdf_file_object_tensile_specimens = self.HDFfile.getTensileSpecimens()
        if hdf_file_object_tensile_specimens.ok == True:
            self.tensile_specimens_type_PandasDataFrame = hdf_file_object_tensile_specimens.data
        else:
            print ( hdf_file_object_tensile_specimens.message )
            raise ValueError

#       
#   test content of data frame
#            
        
        string_pandasDataFrame = self.tensile_specimens_type_PandasDataFrame.to_string()
        test_pandasDataFrame_md5 = HL.md5(string_pandasDataFrame.encode()).hexdigest()
        
        if test_pandasDataFrame_md5 != self.test_pandasDataFrame_tensile_md5:
            print ( 'test failed for contens of data frame')
            raise ValueError            
            
        self.HDFfile.closeFile()
       
       


if __name__ == '__main__': #pragma: no cover

#    unittest.main()
    pass


def test_the_test():
    from time import time
    t0=time()
    tester = test_hdf5_io()
    tester.setUp()
    tester.test_hdf5_io()
    t1=time()
    print('elapsed '+format(t1-t0, '2.2f')+' s')


test_the_test()

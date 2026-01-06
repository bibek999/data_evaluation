from hdf5handler import hdf5
from ifwAux.Auxiliary import foo, orderedlist
LF = '\n'
from math import pi
    
from argparse import ArgumentParser

def getArgs():
    parser = ArgumentParser(description = 'upload scan3d-data (hdf5)', usage='%(prog)s [options] ', epilog='(c) MPA-IfW TU Darmstadt, 2025')
    parser.add_argument('-i', '--hdf5-file', required = True,  help = 'hdf5-file to be dumped')
    parser.add_argument('-d', '--temp-folder', required = True, help = 'folder where contents are stored temporarily')
    parser.add_argument('-r', '--request-id', required = True, help = 'unique-string (thread-safe program execution)')
    parser.add_argument('-p', '--preview', action = 'store_true', help = 'preview of contents without extracting images')    
    
    args = parser.parse_args()
    return foo(hdf5_filename = args.hdf5_file, temp_folder = args.temp_folder, 
               request_id = args.request_id, preview = args.preview) 


def writeStatusFile(tempfolder, req_id, row):
    fh = open(tempfolder + '/{0}_status.txt'.format(req_id), 'a')
    fh.write(str(row) + LF)
    fh.close()
    
def writePSQLdata(tempfolder, req_id, row):
    fh = open(tempfolder + '/{0}_psql_data.txt'.format(req_id), 'a')
    fh.write(str(row) + LF)
    fh.close()
    

def __removeLeadingNumbers(s):
    while s.startswith(('0', '1', '2', '3', '4', '5', '6', '7', '8', '9')):
        s = s[1:]
    return s

def process_hdf5(args):

    tempfolder = args.temp_folder
    req_id = args.request_id
    if tempfolder.endswith('/'):
        pass
    else:
        tempfolder += '/'

    
    # create instance of hdf5handler
    
    HD = hdf5.CLASS_hdf5_handler()
    
    # open file in read-mode
    
    fn_source = args.hdf5_filename    
    
    res = HD.openFile( fn_source, t_mode = 'r' )
    if res.ok == False:
        writeStatusFile(tempfolder, req_id, foo(data_type = 'status',  ok = False, message = res.message))
        return
    
    
    datasets = { }
    
    for data_type in ['scan3d', 'scan3d_image', 'scan3d_marker']:
        
        res = HD.getDataByType( data_type )
        if res.ok == False:
            if data_type != 'scan3d_marker':    # scan3d and scan3d_image required
                writeStatusFile(tempfolder, req_id, foo(data_type = 'status',  ok = False, message = res.message))
                HD.closeFile()
                return
            else:
                res.data = [ ]  # scan3d_marker not mandatory; return empty list if table is not accessible
            
        datasets[ data_type ] = res.data
        for d in res.data:
            d.data_type = data_type
            try:
                d.test_duration = d.testduration
            except:
                pass
                
            try:
                d.specimen = __removeLeadingNumbers(d.specimen)
            except:
                pass
                
            try:
                d.rotation_angle = int(round ( d.rotation_angle / pi * 180, 0))
                _, _, rad_str = d.filename.split('_')
                d.filename = d.filename.replace(rad_str, str(d.rotation_angle) + '.png' )
            except:
                pass
                
            writePSQLdata(tempfolder, req_id, d)
        
    specimens = orderedlist()
    for s3d in datasets['scan3d']:
        
        res = HD.getDataByType('scan3d_image', condition = ["section=='{0}'".format(s3d.section)] )
        if res.ok == True:
            s3d.no_of_images = len(res.data)
            writeStatusFile(tempfolder, req_id, s3d)
            specimens.add(s3d.specimen)
            tdur = s3d.testduration
            spec = s3d.specimen
    
    if len(specimens) > 1:
        writeStatusFile(tempfolder, req_id, foo(data_type = 'status',  ok = False, message = 'file contains multiple specimens'))
        HD.closeFile()
        return
    
    writeStatusFile(tempfolder, req_id, foo(data_type = 'specimen',  specimen = spec, test_duration = tdur))    
    writeStatusFile(tempfolder, req_id, foo(data_type = 'status',  ok = True))
    
    if args.preview == False:
        for imd in datasets['scan3d_image']:
            res = HD.readBinaryData(t_filename_hash = imd.filename_hash)
            if res.ok == False:
                pass
            else:
                pass
                fhbin = open(tempfolder + imd.filename, 'wb')
                fhbin.write(res.binary_data)
                fhbin.close()
    
    HD.closeFile()
  
  

commandline_args = getArgs()
process_hdf5(commandline_args)

#
# requirements: installation of hdf5handler and ifwAux
# in virtual python env
# 
# hdf5handler (automatically) installs dependencies like pytables and numpy
#


def scan3d_test():
    
    from hdf5handler import hdf5
    from hdf5handler.lib.hdf5Aux import readBinaryFile
    from ifwAux.Auxiliary import foo
    from pathlib import Path
        
    # create instance of hdf5handler
    
    HD = hdf5.CLASS_hdf5_handler()
    
    # open file in write-mode
        
    HD.openFile( '/data/temp/kann_gleich_weg/scan3d_shut.hdf5', t_mode='w')
    
    #
    # testdata: 2 x 36 tiff files for layer 1 and layer 2
    
    source_dir = Path('/data/temp/kann_gleich_weg/scan3d_test_data/1120fCB6z9')
    
    files = { }
    files['layer1'] = sorted ( (source_dir / 'layer1' ).glob('*tiff') )
    files['layer2'] = sorted ( (source_dir / 'layer2' ).glob('*tiff') ) 
    
    from datetime import datetime
    ts = datetime.today().strftime('%Y-%m-%d')    # time stamp (date)
    
    #
    # arbitrary example values for scan lines
    
    positions = { 'layer1' : (2.7, 13.5), 'layer2' : (3.05, 13.85) }
    
    #
    # process files:
    
    scans = [ ]
    for layer in ['layer1', 'layer2']:
        for no, file in enumerate(files[layer]):    # files sorted by layer, by filename

            
            binny = readBinaryFile( file )          # read binaryFile returns xyz.ok = True/False and xyz.binary_data
            if binny.ok == False:
                raise Exception('file error', file)

            s = str(file)
            fn = s[1+s.rfind('/'):]
            
            #
            # writeBinaryData returns the "hashed filename" within hdf5-file
            
            hash = HD.writeBinaryData(t_binary_data = binny.binary_data,
                                      t_filename = fn, t_created_by = 'automated' )    
    
            
            #
            # write tyble entry for each individual image
            
            s3d_image = { 'specimen' : 'fCB6z9', 'specimen_index' : 35538, 
                          'section' : layer, 'filename' : fn, 'filename_hash' : hash, 
                          'rotation_angle' : no * 20.0 }
                          
            HD.writeDataset(foo(data_type = 'scan3d_image', data = [s3d_image]))
    
    
        #
        # write scan meta data for each layer
    
        p1, p2 = positions[layer]
        scans.append (        
                        {   'specimen' : 'fCB6z9', 'specimen_index' : 35538, 
                            'specimen_status' : 'unbroken', 
                            'specimen_type' : 'round', 'section' : layer, 
                            'person' : 'Erwin Lindemann', 'date' : ts, 'comment' : 'no comment', 
                            'test_duration' : 1120.0, 
                            'evaluation_position_0' : p1, 'evaluation_position_1' : p2  
                        }
                    )
            
    HD.writeDataset(foo(data_type = 'scan3d', data = scans))

    
    HD.closeFile()


def extract_scan3d():
    
    from hdf5handler import hdf5
    from pathlib import Path
    
    pa = Path('/data/temp/d74_3dscans/4790bFA6za9')
    dest = Path('/data/temp/d74_3dscans/4790bFA6za9/binfiles')
        
    # create instance of hdf5handler
    
    HD = hdf5.CLASS_hdf5_handler()
    res = HD.openFile(pa / '4790bFA6za9_long_half.hdf5')
    if res.ok == False:
        print(res.message)
        exit
    binfiles = HD.listBinaries()
    for ha in binfiles.hashes:
        bin = HD.readBinaryData(t_filename_hash = ha)
        fh = open(dest / 's3d_image_{0}.png'.format(ha), 'wb')
        fh.write(bin.binary_data)
        fh.close()
    HD.close()


extract_scan3d()



#! /bin/python3
#
# convert xlsx, csv or text files into hdf5-format for DESA 42
#

from ifwAux.Auxiliary import foo, getDateStr, separatePathFileExtension

try:
    import hdf5 # firstly try to import directly (useful for debugging)
    from lib.hdf5Aux import readBinaryFile, readBinBatchFile
    from lib.unitDefinition import getCreepRuptureUnits, getTensileUnits
    from lib.csvExcelInterface import CSV_Excel_Reader, DataPreprocessor
    from lib.hdf5commandLineInterface import getArgs
    from _version import version as VERSION
    
except:
    from hdf5handler import hdf5    # secondly load from installed module
    from hdf5handler.lib.hdf5Aux import readBinaryFile, readBinBatchFile
    from hdf5handler.lib.unitDefinition import getCreepRuptureUnits, getTensileUnits
    from hdf5handler.lib.csvExcelInterface import CSV_Excel_Reader, DataPreprocessor
    from hdf5handler.lib.hdf5commandLineInterface import getArgs
    from hdf5handler._version import version as VERSION
    


def process():
    args = getArgs(VERSION)
    if args.ok == False:
        print ('ERROR: '+args.message)
        return

        
    if args.read != None:
        
        if args.read.endswith('hdf5'):
            filename_read=args.read
        else:
            filename_read=args.read+'.hdf5'
        
        HDF5=hdf5.CLASS_hdf5_handler(logfile = args.log_file)
        res=HDF5.openFile(t_filename=filename_read)
        if res.ok==False:
            print('ERROR: '+res.message)
            return
            
            
        heats=HDF5.getHeats()
        for h in heats:
            print(str(h))
            
        specs=HDF5.getSpecimens()
        for s in specs:
            print(str(s))
            
        
# defaults: temperature_kelvin' : False, 'time_seconds':False        
        
        data = HDF5.getBrokenSpecimens(temperature_kelvin=True).data
        n=len(data)
        print ('broken: '+str(n))
            
        data = HDF5.getUnbrokenSpecimens(temperature_kelvin=True).data
        n=len(data)
        print ('unbroken: '+str(n))

        data = HDF5.getCreepRuptureSpecimens(temperature_kelvin=True).data
        n=len(data)
        print ('all: '+str(n))
        
        sout=data.to_string()
        print(sout)
        
            
        HDF5.closeFile()
    
        return
    
        
#
#   try to read input data
#
#
# images files are detected in commandline interface by file extension (png, jpeg, jpg, tiff)
# document files are detected in commandline interface by file extension (pdf, docx, odt)
# first step: test if image or document file is readable
#
    
    if args.input_type == 'image' or args.input_type == 'document':
        binaryData = readBinaryFile(args.input)
        if binaryData.ok==False:
            print('ERROR: '+binaryData.message)
            return
        _, original_file_name, _ = separatePathFileExtension(args.input)
        
    elif args.input_type == 'binary':
        bin_batch = readBinBatchFile(args.input)
        if bin_batch.ok==False:
            print(bin_batch.message)
            return
        
    elif args.input_type == 'experimental_data':
        try:            
            HD=hdf5.CLASS_hdf5_handler()
            global_config_path = HD.getConfigPath()
        except:
            raise ValueError('could not determine config path')

        CSVExcel = CSV_Excel_Reader(config_path = global_config_path, logfile=args.log_file)
        
# type of data is controlled by args.type
#
#   crd:     creep_rupture data
#   tensile: tensile data 
#   creep:   creep-data, i.e. creep curves
#
#   lambda: special-format which includes multiple data_types and is handled different from standard experimental data
# 
# Because of the use of individual theasaurus' the data type is difficult to be detected automatically
# by CSVExcel-Reader. Therefore data type from commandline interface is transferred as parameter
#

        if args.type == 'lambda':
            lambda_data_set = CSVExcel.readLambdaCSV(args.input)
            if lambda_data_set.ok==False:
                print('ERROR: '+lambda_data_set.message)
                return
            if args.create.endswith('hdf5'):
                fout=args.create
            else:
                fout=args.create+'.hdf5'
                
            HDF5=hdf5.CLASS_hdf5_handler(logfile=args.log_file)
            
            res=HDF5.openFile(t_filename=fout, t_mode='w')
            if res.ok==False:
                print('ERROR: '+res.message)
                return
            res=HDF5.writeLambdaDataset(lambda_data_set)
        
            HDF5.closeFile()
            return                


        experimental_data = CSVExcel.readData(args.input, args.type)
        if experimental_data.ok == False:
            print('ERROR: '+experimental_data.message)
            return        
            
#        flag_for_dataset = {'crd':'creep_rupture', 'tensile':'tensile', 'creep':'creep'}
#        experimentalDataset = foo(data=experimental_data.data, data_type=flag_for_dataset[args.type])                        
        
#
# the DataProcessor provides some basic functions:
#  assign consecutive number to data set entries
#  extract a unique list of heats from data set
#  extract a list of specimens from data set
#  set the SSRT-flag for tensile data sets
#
# Data-Prepocessing is made BEFORE attempt to create hdf5-file
#
        DPP=DataPreprocessor()
        heatData = DPP.getHeatList(experimental_data)
        specimenData = DPP.getSpecimenList(experimental_data)
        
        DPP.setMaterialIndex(experimental_data)
        
        experimentalDataset = DPP.setFlags(experimental_data)
        
        
        
#        experimentalDataset = DPP.set_special_flags(experimental_data)
        
#        if args.type =='tensile':
#            experimentalDataset=DPP.set_SSRT_flag(experimentalDataset)
#            
#        if args.type =='crd':
#            experimentalDataset=DPP.set_is_broken_flag(experimentalDataset)             

        

        
        
# #########################################################################################
# ###  create-mode: create new file with experimental data set from csv or excel input  ###
# #########################################################################################
        
    if args.create != None:

        
        meta=foo(data_type='meta_data', 
                 data=[{'date' : getDateStr(True), 'author' : args.author, 'id' : 1}])
                 
        if args.source != None:
            meta.data[0]['source'] = args.source
        
        units=[]
        for subset in experimentalDataset.data:
            if subset.data_type == 'creep_rupture':
                units.append( getCreepRuptureUnits() )
            if subset.data_type == 'tensile':
                units.append( getTensileUnits() )                
    
        
        if args.create.endswith('hdf5'):
            fout=args.create
        else:
            fout=args.create+'.hdf5'
        from os.path import exists as file_exists
        if file_exists(fout)==True and args.force==False:
            print('target file {0} exists\nuse option -f to overwrite'.format(fout))
            return
        
       
        HDF5 = hdf5.CLASS_hdf5_handler(logfile = args.log_file)
        
        res = HDF5.openFile(t_filename = fout, t_mode = 'w')
        if res.ok==False:
            print('ERROR: ' + res.message)
            return
        res = HDF5.writeDataset(meta)
        for unit in units:
            res = HDF5.writeDataset(unit)
        res = HDF5.writeDataset(heatData)
        res = HDF5.writeDataset(specimenData)        
        
        for subset in experimentalDataset.data:
            res = HDF5.writeDataset(subset)
        
        
        HDF5.closeFile()
        return
        
        
        
# #########################################################################################
# ###      append-mode: append experimental data set or image to existing file          ###
# #########################################################################################

    if args.append != None:
#
# 1. try to open hdf5-container READ-ONLY, to which image or data set must be appended 
#
        
        if args.append.endswith('hdf5'):
            fout=args.append
        else:
            fout=args.append+'.hdf5'
        
        HDF5 = hdf5.CLASS_hdf5_handler(logfile=args.log_file)
        res = HDF5.openFile(t_filename=fout, t_mode='r')
        if res.ok==False:
            print('ERROR: '+res.message)
            return
        
#
# 2. make check, if pre-requisites for upload are fullfilled. 
#    the handling is different for images, arbitrary binaries and data sets.
#
        
        if args.input_type == 'binary':
            HDF5.closeFile() # file was opened in read-mode and is closed anyhow
            
            HDF5.openFile(t_filename = fout, t_mode='a') # and re-opend in append mode
            
            for file in bin_batch.files:
                binData = readBinaryFile(file.source_folder + file.hash)
                if binData.ok == True:
                    HDF5.writeBinaryData( t_binary_data   = binData.binary_data, 
                                          t_created_by    = file.author, 
                                          t_filename      = file.original_filename, 
                                          t_filename_hash = file.hash )
            HDF5.closeFile()
        
        
        elif args.input_type == 'image':
            
#
#  2.1 check, if corresponding heat oder specimen ('parent') exists in container
#
            if args.heat != None:
                res = HDF5.getHeatId(args.heat)                   
                parent_type = 'heat'
                parent = args.heat
                parent_id = res.id
            elif args.specimen != None:
                res = HDF5.getSpecimenId(args.specimen)
                parent_type = 'specimen'
                parent = args.specimen
                parent_id = res.id
            
            HDF5.closeFile() # file was opened in read-mode and is closed anyhow
            
            if res.ok==False:
                print('ERROR: '+res.message)
                return
                

#
# if so far no objections, the image data is written to file
#
            
            res=HDF5.openFile(t_filename=fout, t_mode='a')  # open for appending data
            
# 2.2 write image data (binary data
            
            hashed_name = HDF5.writeBinaryData(t_binary_data = binaryData.binary_data,
                                               t_filename = original_file_name, t_created_by = args.author )
            
            
# 2.3 write image meta-data                       
            
            dataSet={ 'description'     : args.description, 
                      'magnification'   : args.magnification, 
                      'preparation'     : args.preparation, 
                      'filename'        : original_file_name, 
                      'filename_hash'   : hashed_name, 
                      'parent_id'       : parent_id, 
                      'parent'          : parent,
                      'parent_type'     : parent_type }
                      
            image_meta_data=foo(data_type='image', data=[dataSet])
            res=HDF5.writeDataset(image_meta_data)
            

            
            HDF5.closeFile()
            
# ###################### END of appending image ################
#
#

        elif args.input_type == 'document':
            
            
            HDF5.closeFile() # file was opened in read-mode and is closed anyhow
                            
#
# the document data is written to file
#
            
            res = HDF5.openFile(t_filename=fout, t_mode = 'a')  # open for appending data
            
# 2.2 write document data (binary data
            
            hashed_name = HDF5.writeBinaryData( t_binary_data = binaryData.binary_data,
                                                t_filename = original_file_name )
            
            
# 2.3 write document meta-data

            
            dataSet = { 'description'     : args.description,
                        'filename'        : original_file_name, 
                        'filename_hash'   : hashed_name, 
                        'parent_id'       : None, 
                        'parent_type'     : '' }
                      
            document_meta_data = foo( data_type = 'document', data = [dataSet] )
            res = HDF5.writeDataset( document_meta_data )
                        
            HDF5.closeFile()
            
# ###################### END of appending document ################
#
#

        elif args.input_type == 'experimental_data':
            
            
#
# 2.4 check, which heats are already within the container
#
            
            #
            # some code to be added here
            #
            
            HDF5.closeFile()
            
            
#
# now write data into
#
            
            res=HDF5.openFile(t_filename=fout, t_mode='a')  # open for appending data
            
            meta=foo(data_type='meta_data', 
                     data=[{'date' : getDateStr(True), 'author' : args.author, 'id' : 1}])
                     
            if args.source != None:
                meta.data[0]['source'] = args.source                     

            
            units=[]
            for subset in experimentalDataset.data:
                if subset.data_type == 'creep_rupture':
                    units.append( getCreepRuptureUnits() )
                if subset.data_type == 'tensile':
                    units.append( getTensileUnits() )             
            
            
            res=HDF5.writeDataset(meta)
            
            for unit in units:
                res=HDF5.writeDataset(unit)
            res=HDF5.writeDataset(heatData)
            res=HDF5.writeDataset(specimenData)        
        
            for subset in experimentalDataset.data:
                res=HDF5.writeDataset(subset)
            
            
            HDF5.closeFile()

process()

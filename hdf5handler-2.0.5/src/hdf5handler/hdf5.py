from ifwAux.Auxiliary import foo, sortByAttribute, getDateStr, str_to_bool

try:
    from lib.hdf5Aux import getTableDefinition, getDataTypeDefinition, binary2TableData, b64decode, checkMandatory
    from lib.hdf5log import setup_logger    
    
except:
    from hdf5handler.lib.hdf5Aux import getTableDefinition, getDataTypeDefinition, binary2TableData, b64decode, checkMandatory
    from hdf5handler.lib.hdf5log import setup_logger    


import tables as TB
import numpy as np
from numpy import nan as NAN
import math
import pandas as pd


try:
    from hdf5handler._version import version as __version__
except:
    from _version import version as __version__


class CLASS_hdf5_handler():
    
    def __init__(self, **args):
        valid_args = ['quiet', 'base_dir', 'logfile']
        for k in args.keys():
            try:
                valid_args.index(k)
            except:
                raise ValueError('CLASS_hdf5_handler: argument {0} not recognized'.format(k))
            self.__setattr__(k, args[k])
        try:
            self.quiet
        except:
            self.quiet=True    # suppress text output
        
        self.debug_output = False
        try:
            if self.logfile != None:
                self.debug_output = True
                self.handle_logger =  setup_logger(self.logfile)            
        except:
            pass       
           
        self.zlibfilter = TB.Filters(complevel=5, complib='zlib', fletcher32=True)
        
        #
        # first check whether a parameter is given anyhow
        
        try:
            self.base_dir            
            
        except:
            import importlib_resources
            try:
                self.base_dir = importlib_resources.files('hdf5handler')
            except:
                raise ValueError('*** neither base dir defined, nor hdf5handler modul installed ***')
            
        self.config_path = self.base_dir / 'config'
        dataTypeDefinitionFile = self.config_path / 'dataTypeDefinition_default.txt'
        
        try:
            self.DATA_TYPES=getDataTypeDefinition(dataTypeDefinitionFile)
        except:
            message='__init__: dataTypeDefinitionFile {0} not read'.format(str(dataTypeDefinitionFile))
            if self.debug_output==True:
                self.handle_logger.exception(message)
            raise ValueError (message)

        
    #
    # getConfigPath is required by CSV/EXCEL-Interface in order to find thesaurus-files
    #
        
    def getConfigPath(self):
        return self.config_path
        
    def getBaseDir(self):
        try:
            return self.base_dir
        except:
            return None
        
            
    
    def openFile(self, t_filename=None, t_mode='r'):
        try:
            self.hdf5 = TB.open_file(t_filename, mode=t_mode, title="data container for desa42")
        except:
            if self.debug_output==True:
                self.handle_logger.info('openFile: hdf5 file {0} could not be read'.format(t_filename))
            return foo(ok=False,  message='hdf5 file {0} could not be read'.format(t_filename))
        if self.quiet == False:
            print('*** HDF5 file {0} opened'.format(t_filename))
        self.open_file=t_filename
        return foo(ok=True)
        
    def closeFile(self):
        self.hdf5.close()
        if self.quiet == False:
            print('*** HDF5 file {0} closed'.format(self.open_file))
            
    def __check_args(self, t_args, t_defaults):
        for k in t_args.keys():
            try:
                t_defaults[k]           # check whether argument k is allowed anyhow
            except:
                raise ValueError('argument {0} not recognized'.format(k))
                
        for k in t_defaults.keys():     # take argument, where given, or use default value instead
            try:
                self.__setattr__(k, t_args[k])
            except:
                self.__setattr__(k, t_defaults[k])
         
    def __decodeStrings(self, df, cols):
        for c in cols:
            df[c]=df[c].str.decode('utf8')
            
    def __time2seconds(self, df):
        df['creep_rupture_time']=df['creep_rupture_time']*3600
        df['elapsed_time']=df['elapsed_time']*3600
        
    def __temp2kelvin(self, df):
        df['temperature']=df['temperature'] + 273.15            
        
#
# translate typedef from table definition files into pytables-syntax
#
    def __type_def__(self, t_code):
        '''
        Special method 
        
        @param t_code (string) from table definition file
        @rtype pytables type
        
        exception: program abort for invalid (unknown) t_code 

        '''
        if t_code.startswith('text'):
            col=int(t_code[4:])
            return TB.StringCol(col)
            
        if t_code.startswith('float'):
            return TB.Float32Col()
            
        hdf5_type={'date':TB.Time32Col(), 
                   'integer':TB.Int32Col(), 
                   'float':TB.Float32Col(),
                   'double':TB.Float64Col(),
                   'boolean':TB.BoolCol()}
        try:
            return hdf5_type[t_code]
        except:
#            self.handle_logger.exception('type def {0} not allowed'.format(t_code))
            raise ValueError('__type_def__: type def {0} not allowed'.format(t_code))        
            

#
# definition of empty cells, dependent on data type
#
        
    def __void__(self, t_code, v=NAN):
        '''
        Special method 
        
        @param t_code (string) from table definition file
        @rtype returns filling element for empty values
        '''
        if t_code.startswith('text'):
            return ''
        if t_code.startswith('float'):
            return v
        if t_code.startswith('int'):
            return -1
        if t_code.startswith('bool'):
            return False          

    
    def __createNode__(self, t_path):
        '''       
            @param t_path: string with completed definition, e.g. /first/second/third
            @rtype returns handle on target node
        '''
        
        stripped_path = t_path.strip('/')  # trailing or leading slashes removed (internal slashes "survive")
        entries=[e for e in stripped_path.split('/')] 
        
        base='/'
        for entry in entries:
            try:
                node=self.hdf5.get_node(base + entry)
            except:
                node = self.hdf5.create_group(base, entry, 'some description')
            base += entry+'/'
        return node
        
    def __createTable__(self, t_node, t_tableDef):
        '''
        Special method 
        
        @param t_node handle on node
        @param t_tableDef: dictionary (from table definition file) with table_name and column definition
        @rtype returns handle on freshly generated table
        '''
        cols={}
        for k in t_tableDef.columns.keys():
            cols[k]=self.__type_def__(t_tableDef.columns[k])
        table = self.hdf5.create_table(t_node, t_tableDef.table, cols, filters=self.zlibfilter)
                
#
# set user attributes
#
        table.set_attr('release', __version__)
#        for attribute in ['data_type_definition_file', 'release', 'standard']:
        for attribute in ['data_type_definition_file', 'standard']:
            try:
                value = t_tableDef.__getattribute__(attribute)
                table.set_attr(attribute, value)
            except:
                pass
            
            
        return table
        
        

        
# #######################################################################################
# function writeDataset                                                                 #
#   - reads table definition file --> node, table name, column name and column type     #
#   - creates nodes and table, where not yet existing                                   #
#   - write data into table                                                             #
# function can be used both for writing to new file or appending to existing file       #
# #######################################################################################


    def writeDataset(self, t_dataset):
        '''
        Public method 
        
        @param t_dataset: data type and data
        @type type nested object (dummy class foo)
        '''
        
        
#
#       length of t_dataset.data contains >=1 or return
#
        if len(t_dataset.data) < 1:
            return foo(ok = False, message = 'no data records') 
        
        
        data_type = t_dataset.data_type
#
# read table definition file
#       
                
        try:
            file_name_TableDefinition = self.DATA_TYPES[data_type]       # program aborts for unknown data_type
        except:
            if self.debug_output==True:
                self.handle_logger.exception('writeDataset: unsupported data_type ' + data_type)
            raise ValueError ('writeDataset: unsupported data_type ' + data_type)
            
            
        try:
            p = self.config_path / file_name_TableDefinition
            tableDef=getTableDefinition( p )  # getTableDefintion throws exception if file not read
#            tableDef=getTableDefinition(self.config_path / file_name_TableDefinition)  # getTableDefintion throws exception if file not read
        except:
            if self.debug_output==True:
                self.handle_logger.exception('writeDataset: table definition file {0} not read'.format(file_name_TableDefinition))
            raise ValueError ('writeDataset: table definition file {0} not read'.format(file_name_TableDefinition))
        
#
# check if node already exists, otherwise create
#
        try:
            node=self.hdf5.get_node(tableDef.location)
        except:
            node=self.__createNode__(tableDef.location)
        
#
# check if table already exists, otherwise create
#        
        
        try:
            table=self.hdf5.get_node(node, tableDef.table)
#
# get current length of table (length=0 for fresh
#            
            current_length = len(table.col('id'))

        except:
            table=self.__createTable__(node, tableDef)
            current_length = 0                              # length is 0 for "virgin" table
            
#
# write data into table
#
        id_list = [ ]   # freshly assigned id

        for data in t_dataset.data:
            row=table.row
            for k, val in tableDef.columns.items():
                try:
                    if val.startswith('text'):
                        row[k]=str(data[k]).encode('utf-8')
                    elif val == 'boolean':
                        if isinstance(data[k], bool):
                            row[k] = data[k]
                        else:
                            row[k] = str_to_bool(data[k])
                    else:
                        row[k]=data[k]
                except:
                    row[k]=self.__void__(val)
            current_length += 1
            row['id'] = current_length                      # id (integer) automatically incremented/assigned
            id_list.append( current_length )            
            row.append()
            
            
        self.hdf5.flush()
        return foo( ok = True,  id_list = id_list )
        
        
    def writeLambdaDataset(self, t_lambda_data_set):
        data_types = { }
        for row in t_lambda_data_set.data:
            dt = row['data_type']
            try:
                data_types[ dt ].data.append(row)
            except:
                data_types [ dt ] = foo(data_type = dt,  data = [row])
        for datatype, dataset in data_types.items():
            self.writeDataset( dataset )

        
#        data=foo(data_type=row['data_type'], data=[row])
#        self.writeDataset(data)
            
            
# #######################################################################################
# function writeBinaryData                                                                  #
#   - creates entry in file registry
#   - creates new table with hash of filename
#   - data is stored as base64 text, column width 128
# #######################################################################################            
            
    def writeBinaryData(self, t_binary_data = None, t_created_by = None, 
                              t_filename = None, t_filename_hash = None):
        '''
        Public method 

        @param t_binary_data (binary): binary-data-object
        @param t_filename (string): original filename
        @param t_created_by (string): Who did the upload
        
        returns
            hashed filename plus timestamp

        '''
        import hashlib as HL
        from time import time
        
        if t_filename_hash != None:
            
            filename_hash = t_filename_hash     # possibility to predefine a hashed name
            
        else:                                   # automatic generation of a hashed name
            
            filename_hash = 'bin_' + HL.md5( ( t_filename + str(time()) ).encode() ) . hexdigest()
        
    #
    # registry:
        
        row = [ { 'date' : getDateStr(True), 'created_by' : t_created_by, 
                  'filesize' :len(t_binary_data), 'filename' : t_filename, 'filename_hash' :  filename_hash}]

        data = foo(data_type = 'binary_file', data = row)
        self.writeDataset(data)
        
    #
    # data:
    
        binfile_node = self.__createNode__('/binaries/files')
        
        base64table = self.hdf5.create_table( binfile_node, filename_hash, 
                                             { 'lines_base64': TB.StringCol ( 128 ) }, filters = self.zlibfilter )
        
                                             
        b2t = binary2TableData( t_binary_data )  
        base64table.append( b2t )
        
#        self.hdf5.flush()
                                
        return filename_hash    #   for further usage
        

# #######################################################################################
# function readBinaryData                                                               #
#   - search file registry for filename or filename_hash                                #
#   - return nested oobject (foo) with ok-flag, message and data, if successful         #
# #######################################################################################            

    def readBinaryData(self, t_filename = None, t_filename_hash = None):
        if t_filename != None:
            cond = 'filename == "{0}"'.format(t_filename)
            search_key = t_filename
        elif t_filename_hash != None:
            cond = 'filename_hash == "{0}"'.format(t_filename_hash)
            search_key = t_filename_hash
        else:
            return foo(ok=False, message='no search criterion provided')
            
        bin_object = self.getDataByType('binary_file', condition = [cond])            
        if bin_object.ok==False:         # hdf5 file does not contain any binaries
            return bin_object
            
        if len(bin_object.data) == 0:    # hdf5 file does not contain requested binary for filename or filename_hash
            return foo (ok=False, message='file {0} does not exist'.format(search_key))
            
        if len(bin_object.data) > 1:     # hdf5 file contains multiple binaries of requested filename
            return foo (ok=False, message='search for {0} ambiguous'.format(search_key))                
            
        if len(bin_object.data) == 1:
            bin_object = bin_object.data[0]
            
            text64 = ''
            for row in self.hdf5.get_node('/binaries/files', bin_object.filename_hash).read():
                entry = row['lines_base64'].decode('utf-8')
                text64 += entry
            bin_object.binary_data = b64decode(text64)
            bin_object.ok = True
            return bin_object
                

# #######################################################################################
# function listBinaries                                                                 #
#   - search file registry for entries                                                  #
#   - return nested oobject (foo) with ok-flag, message and data, if successful         #
# #######################################################################################

    def listBinaries(self):
        bin_object = self.getDataByType('binary_file')            
        if bin_object.ok==False:
            return bin_object
            
        return foo( ok=True, files  = [d.filename for d in bin_object.data], 
                             hashes = [d.filename_hash for d in bin_object.data] )
                             
                             
# #######################################################################################
# function writeCoefficients                                                            #
#   - write arbitry (model) coefficients into container                                 #
#   - return nested object (foo) with ok-flag, and if not successful                    #
# #######################################################################################
                             
                             
    def writeCoefficients(self, **args):
        '''
        Public method 

        @param dataset_id (string): identifies a subset within list of coefficients
        @param coeff: dictionary with values
        
        '''
        
        for arg in ('dataset_id', 'coeff'):
            try:
                args[arg]
            except:
                raise ValueError ('argument {0} missing'.format (arg) )
        
        meta = foo( data_type = 'coefficients',  data = [] )
        for k, v in args['coeff'].items():
            ds = {'coeff_name' : k, 'dataset_id' : args['dataset_id'] }
            try:
                ds ['coeff_value'] = float(v)
            except:
                ds ['keyword'] = v
            meta.data.append ( ds )
            
        return self.writeDataset(meta)
        
# #######################################################################################
# function readCoefficients                                                             #
#   - returns dictionary with coefficients                                              #
#   - dictionary is empty if no coefficients exists  for given dataset_id               #
#   - values are per default returned as integer if possible                            #
# #######################################################################################
                             
    def readCoefficients(self, t_dataset_id=None, convert_integer = True):
        '''
        Public method 

        @param t_dataset_id (string): identifier for subset in coefficients
        @param convert_integer (defaults to True): returns "even" floats as integer

        '''
        coeff_object = self.getDataByType('coefficients', condition = ["dataset_id=='{0}'".format(t_dataset_id)])
        if coeff_object.ok == False:
            return { }                  # empty dict
        res = { }
        for d in coeff_object.data:
            if math.isnan(d.coeff_value):
                res [d.coeff_name] = d.keyword
            else:
                if convert_integer==True and int(d.coeff_value) == d.coeff_value:
                    res [d.coeff_name] = int(d.coeff_value)
                else:
                    res [d.coeff_name] = d.coeff_value
        return res
        
        
# #######################################################################################
#                    write arbitrary list entries to container                          #
#              remark: the Container must be opened prior to accessing (w or a)         # 
# #######################################################################################

    def writeArbitraryData(self, t_dataset):
        '''
            t_dataset: list of nested objects with keyword and value
            returns nested object (foo, with ok and message, if false)
        '''
        for d in t_dataset:
            d['value'] = str(d['value'])
        
        meta = foo( data_type = 'arbitrary',  data = t_dataset )
        return self.writeDataset(meta)


    def readArbitraryData(self, convert = False):
        '''
            convert = True --> convert strings to numtype where possible
        '''
        res = self.getDataByType('arbitrary')
        if res.ok == False:
            return foo(ok=False,  message='arbitrary data', data = [] )
            
        if convert == True:
            for d in res.data:
                try:
                    d.value = int(d.value)
                except:
                    try:
                        d.value = float(d.value)
                    except:
                        pass
            
        return res


# #######################################################################################
#                    retrieve data from container                                       #
#              remark: the Container must be opened prior to accessing                  # 
# #######################################################################################

    def __openTable(self, t_data_type):
        '''
            get handler on table
            @param t_data_type (string) creep_rupture, tensile, specimen etc
            returns tuple with handle on file, primary key and columns
        '''
        
#
#   __openTables gets name of table and node from table definition file
#
                
        try:
            fnTableDefinition = self.DATA_TYPES[t_data_type]     # expression crashes for invalid data_type
            tableDef=getTableDefinition(self.config_path / fnTableDefinition)  # expression crashes for non existing file            
            
            table_reference = self.hdf5.get_node(tableDef.location, tableDef.table)
      
            ### table_reference.colnames # acutally existing columns
            
            accessible_columns = []
            ignored_columns = []
            for col in tableDef.column_names:
                if col in table_reference.colnames:
                    accessible_columns.append(col)
                else:
                    ignored_columns.append(col)
                    
            try:
                mandatory_entries = tableDef.mandatory
            except:
                mandatory_entries = [ ]        
    
            text_col = []
            for col in accessible_columns:
                if tableDef.columns[col].startswith('text'):
                    text_col.append(col)
    
            return foo( ok = True, table = table_reference, pkey = tableDef.primary_key, 
                        cols = accessible_columns, col_types = tableDef.columns, 
                        ignored_cols = ignored_columns, 
                        text_columns = text_col, 
                        mandatory = mandatory_entries)
            
        except:
            return foo (ok=False, message='table {0} not accessible'.format(t_data_type))
            
            
    def getListOfDataTypes(self):
        '''
            return list of strings
            This function DOES NOT search hdf5 file for all entries but uses the data-definition type
            for looking for existing entries
        '''
        
        list_of_types = []
        for data_type in self.DATA_TYPES.keys():
            res = self.__openTable(data_type)
            if res.ok==True:
                list_of_types.append(data_type)

        return list_of_types
    
    


    def getDataByType(self, t_data_type, **args):
        '''
            retrieve data directly from tables
            @param t_data_type (string) creep_rupture, tensile, specimen etc
            
            @param args:
                condition:        list of conditions like "id==15" or "stress > 20"
                order_by:         key element for sort of data sets
                desc:             boolean for sort in reverse order, if requested
                drop_empty_cols:  boolean
            @param kw:
                desc : reverse order
            
            @returns nested object (foo)
                    ok = True, False
                    data: list of objects with attributes
                    message, if ok=False   
            
            Basic error handling is included, which catches exceptions for invalid data_type or invalid conditions
            
        '''
        
        # check for valid arguments        
        
        valid_args = ['condition', 'order_by', 'desc', 'drop_empty_cols']
        for key in args.keys():
            try:
                valid_args.index(key.lower())
            except:
                return foo(ok=False, message='invalid argument '+key)
                
                
        try:
            condition = ' & '.join(['( {0} )'.format(c) for c in args['condition']])
        except:
            condition = ''
            
        try:
            drop_empty_cols = args['drop_empty_cols']
        except:
            drop_empty_cols = False            
        
        res = self.__openTable(t_data_type)
        if res.ok==False:
            return res
        
        if condition == '':
            row_iter=res.table.read()
            
        else:
            try:
                row_iter=res.table.where(condition)                 # continue with condition
            except:
                return foo(ok=False, message='invalid condition ' + condition)            
                
        
        #
        # down-compatibility: colums according to current table definition are not
        #                     necessarily included in older files! Such columns
        #                     are removed from column list
        #
        
        data = [ ]
        for row in row_iter:
            entry={}
            for col in res.cols:
                try:
                    entry[col] = row[col].decode('utf-8')
                except:
                    entry[col] = row[col]

            data.append(foo(**entry))
            
        if drop_empty_cols == True: # determine if at least on entry exists per each column
            filled_cols = []
            for col in res.cols:
                if res.col_types[col] == 'integer':
                    for d in data:
                        try:
                            if d.__getattribute__(col) != -1:
                                filled_cols.append(col)
                                break
                        except:
                            pass
                
                elif res.col_types[col].startswith('text'):
                    for d in data:                    
                        try:
                            if d.__getattribute__(col) != '':
                                filled_cols.append(col)
                                break
                        except:
                            pass                    
            
                elif res.col_types[col] == 'float' or res.col_types[col] == 'double':
                    for d in data:                    
                        try:
                            if math.isnan(d.__getattribute__(col)) == False:
                                filled_cols.append(col)
                                break
                        except:
                            pass
                            
                elif res.col_types[col] == 'boolean':
                    filled_cols.append(col)             # columns with type boolean never dropped


            res.cols = filled_cols                      # empty cols are dying here
            
        
        try:
            sort_key=args['order_by']
            try:
                desc=args['desc']
            except:
                desc=False
            
            return foo(ok=True, data=sortByAttribute(data, sort_key, t_reverse=desc), 
                        cols=res.cols,  col_types = res.col_types, ignored_cols = res.ignored_cols)
        
        except:return foo(ok=True, data=data,  cols=res.cols,  col_types = res.col_types, ignored_cols = res.ignored_cols)
            

    def getImages(self, specimen_id=None,  heat_id=None):
        if specimen_id==None and heat_id==None:
            image_ref = self.getDataByType('image')
            if image_ref.ok == False:
                return []
            return image_ref.data
        
        if specimen_id != None:
            object_id = self.__getObjectId(specimen_id, 'specimen')
            cond0 = "parent_type=='specimen'"
        elif heat_id != None:
            object_id = self.__getObjectId(heat_id, 'heat')
            cond0 = "parent_type=='heat'"            
        if object_id.ok == False:
            return []
        cond1 = "parent_id=={0}".format(object_id.id)            
        image_ref = self.getDataByType('image', condition = [cond0, cond1])
        if image_ref.ok == False:
            return []
        
        result = []
        for ds in image_ref.data:
            bindata = self.readBinaryData(t_filename_hash = ds.filename_hash)
            result.append(bindata)
        
        return result    
        
        
            

    def getJoinedData(self, t_join=None, t_condition=[]):
        '''
            retrieve data from two tables
            
            @param t_join (str): data_type_1:col_1==data_type_2:col_2 
    
                data is retrieved from data_type_1 and data_type_2 with the request of identity of col_1 and col_2

            @param t_condition DESCRIPTION: list of two condition sets as with function getDataByType 
                first condition set is applied on data_type_1, second on data_type_2

            @returns list of nested objects (foo)
            
            Basic error handling is included, which catches exceptions for invalid data_type or invalid conditions
        '''
        
        table_data = []
        joined_feature = []
        for index, join_condition in enumerate( t_join.split('==') ):
            data_type, feature = join_condition.replace(' ', '').split(':')
            joined_feature.append(feature)
            data_request = self.getDataByType( data_type, condition = t_condition[index] )
            if data_request.ok == False:
                raise ValueError(data_request.message)
            table_data.append(data_request.data)
        
        res = []
        for d1 in table_data[0]:
            for d2 in table_data[1]:
                if d1.__getattribute__(joined_feature[0]) == d2.__getattribute__( joined_feature[1] ):
                    res.append(d1 + d2)
        return res


    
    def __getObjectId(self, t_object, t_data_type):
        '''
            Private method, required to find out whether a specific specimen or heat exists
            
            @param t_object (string) id of heat or specimen
            @param t_data_type ... where to search for
            @returns nested object (foo)
        '''

        res = self.__openTable(t_data_type)
        if res.ok == False:
            return foo(ok=False, id=None, message='required table does not exist')
            
        pkey = res.pkey
        table = res.table
                        
        req = '({0}=="{1}")'.format(pkey, t_object)
        row = table.read_where(req)
        if len(row)==1:
            
            if t_data_type == 'heat':
                col = 'material_index'
            elif t_data_type == 'specimen':
                col = 'specimen_index'
            else:
                col  = 'id'
            return foo(ok = True, id = row[0][col])
        elif len(row)==0:            
            return foo(ok = False, id = None, message='object {0} does not exist'.format(t_object))
        elif len(row)>1:
            return foo(ok = False, id = None, message='object {0} no unique identifier'.format(t_object))
        
        

    def getSpecimenId(self, t_specimen_id):
        '''
            Public method 
        
            @param t_specimen_id (string), e.g. 'uA155z2'
            @returns nested object (foo)
                    ok = True, False
                    id (integer)
                    message, if ok=False            

        '''
        return self.__getObjectId(t_specimen_id, 'specimen')
        
                

    def getHeatId(self, t_heat):
        '''
            Public method 
            
            @param t_heat (string), e.g. 'BAX'
            @returns nested object (foo)
                    ok = True, False
                    id (integer)
                    message, if ok=False
        '''
        return self.__getObjectId(t_heat, 'heat')
        
        
    def getHeats(self):
        '''
        Public method 
        @rtype returns list of heats (strings)
        '''
        res = self.__openTable('heat')
        table = res.table
        pkey = res.pkey
        return [h.decode('utf-8') for h in table.col(pkey)]
    
        
    def getSpecimens(self):
        '''
        Public method 
        @rtype returns list of specimens (strings)
        '''
        res  = self.__openTable('specimen')
        table = res.table
        pkey = res.pkey
        return [s.decode('utf-8') for s in table.col(pkey)]
        
    def __prepare_creepRuptureData(self, **args):
        defaults = {'temperature_kelvin' : False, 'time_seconds' : False, 'mode' : 'all', 
                   'images' : False,  'include_notched' : False,  'include_alternating' : False}
        self.__check_args(args, defaults)
        
        valid_modes = ['broken', 'unbroken', 'all']
        
        try:
            valid_modes.index(args['mode'])
        except:
            if self.debug_output==True:
                self.handle_logger.exception('__prepare_creepRuptureData: mode={0} invalid'.format(args['mode']))
            raise ValueError('mode must be '+str(valid_modes))
    
        res = self.__openTable('creep_rupture')
        if res.ok == False:
            return foo(ok=False,  message='no creep rupture data', data=[])
            
        table = res.table
        cols = res.cols
        text_columns = res.text_columns

        checker = checkMandatory( res.mandatory )
        
        pandasData = { }
        for k in cols:
            pandasData[k] = table.col(k)

        if self.images == True:
            column_images = []
            for spec_id_b in table.col('specimen'):
                spec_id = spec_id_b.decode('utf8')
                column_images.append( self.getImages(specimen_id = spec_id) )
            pandasData['images'] = column_images
                

        df = pd.DataFrame(pandasData)
        df = df[df.initial_stress > 0.001]  
        df_all = df.dropna(subset=['initial_stress', 'temperature'])
        
        
        
#        self.__decodeStrings(df_all, ['heat', 'specimen', 'specimen_status'])
        self.__decodeStrings(df_all, text_columns)
        
        if self.temperature_kelvin == True:
            self.__temp2kelvin(df_all)
            
        if self.time_seconds == True:
            self.__time2seconds(df_all)
            
        #
        # remove notched specimens and alternating creep, if not explicitely desired
        # if explicitely desired, such specs are not removed (and all other specs remain as well)
        
        #
        # for backward-compatibility: exception handler for hdf5-files without required columns
        
        
        if self.include_notched == False:
            try:
                df_all = df_all [ df_all.notched == False ]
            except:
                pass
            
        if self.include_alternating == False:
            try:
                df_all = df_all [ df_all.alternating_creep == False ]
            except:
                pass
                    
        
        #
        # remove incomplete data sets (mandatory entries are defined in table definition file)
    
        drop_flag = [ ]
        
        df_all = df_all.reset_index()
        for index, row in df_all.iterrows():
            drop_flag.append( not checker.test(row) ) 
       
        df_all['drop_flag'] = np.array(drop_flag, dtype = bool)        
        df_all = df_all [ df_all.drop_flag == False ]

        if self.mode == 'broken':
            df = df_all [ df_all.specimen_is_broken == True ]
            df = df [ df.creep_rupture_time > 0.001 ]
            df = df.dropna( subset = ['creep_rupture_time'] )            
            return foo(ok=True,  data = df )
            
        elif self.mode == 'unbroken':
            df = df_all[df_all.specimen_is_broken == False]            
            df = df [ df.elapsed_time > 0.001 ]            
            df = df.dropna( subset = ['elapsed_time'] )            
            return foo(ok=True,  data=df)
            
        else:
            df_broken   = df_all [ df_all.specimen_is_broken == True ]
            df_broken   = df_broken.dropna(subset=['creep_rupture_time'])            
            df_broken   = df_broken[df_broken.creep_rupture_time > 0.001]            

            df_unbroken = df_all [ df_all.specimen_is_broken == False ]
            df_unbroken = df_unbroken.dropna( subset = ['elapsed_time'] )
            df_unbroken = df_unbroken[ df_unbroken.elapsed_time > 0.001 ]  
            
            df_all = pd.concat([df_broken, df_unbroken])
            return foo(ok=True,  data = df_all)

    
    def getBrokenSpecimens(self, **args):      
        return self.__prepare_creepRuptureData(mode='broken', **args)

    def getUnbrokenSpecimens(self, **args):
        return self.__prepare_creepRuptureData(mode='unbroken', **args)
    
    def getCreepRuptureSpecimens(self, **args):
        return self.__prepare_creepRuptureData(mode='all', **args)
                   
    def getTensileSpecimens(self, **args):
        defaults = { 'temperature_kelvin' : False, 'mean' : False}
        self.__check_args(args, defaults)
    
        res = self.__openTable('tensile')
        if res.ok==False:
            return foo(ok=False, message='no tensile data', data = [])
        
        table = res.table
        cols = res.cols
        text_columns = res.text_columns
        pandasData = { }
        for k in cols:
            pandasData[k] = table.col(k)
            
        df = pd.DataFrame(pandasData).dropna(subset=['temperature', 'rm'])
        self.__decodeStrings(df, text_columns)        
        if self.mean == True:
            df = df[ (df.heat == 'mean') | (df.heat == 'MEAN') | (df.heat == 'Mean') ]
        
        if self.temperature_kelvin == True:
            self.__temp2kelvin(df)
        
        return foo(ok=True, data = df)
        
    def getBestTestedCasts(self):
        res = self.getDataByType('arbitrary', condition = ["keyword == 'btc'"])
        btc = [ ]
        if res.ok == False:
            return foo(ok = False, message = 'no best tested casts', data = btc )
        else:
            for d in res.data:
                btc.append(d.value)
            return foo(ok = True, data = btc)
            
        
    def __getParentnameById(self, t_parent, t_id):
        res = self.__openTable(t_parent)
        table = res.table
        pkey = res.pkey
        
        return [h.decode('utf-8') for h in table.col(pkey)]
        pass



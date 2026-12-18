import os
import mmap
import logging
import re
import json
from typing import Union, Callable, Literal, Any, List, Dict
from binascii import hexlify,unhexlify

import numpy as np

from .compiler import Compiler, StreamConfiguration
from .waveforms import WaveformMemory
from .symbolics import ManagedResource, ManagedMemory, Operation, Symbol
from .hardware import RFClk, PSGPIO, ZDMA, AXISSwitch
from .firmware import Firmware
from .firmware_configurations import CONFIG_200

import acadia.utils as utils
import acadia.rfdc as rfdc
from acadia.rfdc import Channel

__all__ = ["StreamConfiguration",
           "HardwarePlatform",
           "Acadia"]

logger = logging.getLogger("acadia")

class HardwarePlatform:
    """
    Methods for configuring the hardware that Acadia is running on
    and interacting with it for common operations. 
    These are intended to be higher-level than those implemented in
    hardware.py, but will call many methods from there.
    """

    def __init__(self, firmware):
        self._firmware = firmware

    # tasks using GPIO
    def reset_plddr0(self):
        PSGPIO.sysfs_write(self._ddr4_c0_sys_rst_gpio, 1)
        utils.sys_nanosleep(1000000)
        PSGPIO.sysfs_write(self._ddr4_c0_sys_rst_gpio, 0)

    def reset_plddr1(self):
        PSGPIO.sysfs_write(self._ddr4_c1_sys_rst_gpio, 1)
        utils.sys_nanosleep(1000000)
        PSGPIO.sysfs_write(self._ddr4_c1_sys_rst_gpio, 0)

    def is_plddr0_cal_complete(self):
        return PSGPIO.sysfs_read(self._ddr4_c0_cal_complete_gpio)
    
    def is_plddr1_cal_complete(self):
        return PSGPIO.sysfs_read(self._ddr4_c1_cal_complete_gpio)
        
    def reset_logic(self):
        """
        Resets the PL logic.
        """

        gpio = self._firmware["ps_gpio"]["sysfs_offset"] + 95
        PSGPIO.sysfs_export(gpio)
        PSGPIO.sysfs_set_direction(gpio, "out")
        PSGPIO.sysfs_write(gpio, 0)
        utils.sys_nanosleep(100000000)
        PSGPIO.sysfs_write(gpio, 1)

    # Clock routines
    def configure_clocks(self, target_frequency, reference="internal"):
        """
        Configures the system clocks. Note that the clocking system will be
        reset and phase relationships among clocks may be reset. Additionally,
        clock dividers and SYSREF divider are synchronized as per the
        requirements for JESD204B (procedure adapted from TI datasheet for
        LMK04828).
        """           

        # Calculate the divider value that we need for the LMK output channels
        # VCO is configured for 3 GHz
        target_frequency = self._firmware["clocks"]["CLK104_PL_CLK"]
        divider = 3e9 / target_frequency
        if round(divider, 6) != round(divider):
            raise ValueError(f"Required frequency {target_frequency} does not"
                " divide the LMK VCO frequency by an integer.")
        divider = int(round(divider))

        # Reset chip and load a default config
        RFClk.LMK.reset()
        RFClk.LMK.set_config()

        # Set reference source
        RFClk.LMK.set_input(0 if reference == "external" else 1)

        # Configure manual SYNC
        RFClk.LMK.set_sync_polarity(False)
        RFClk.LMK.set_sync_mode(1)
        RFClk.LMK.set_sysref_mux(0)

        # Set DCLK output dividers to generate all of the clocks at the PL clock rate and prepare for SYNC
        # Although the regular channel (non-sync) for the sync channel SDCLK_RFDC
        # isn't connected to anything, it needs to be set up in order for the
        # sync signal to be generated
        for output in [RFClk.LMK.DCLK_PL, 
                       RFClk.LMK.DCLK_RFDC_DAC, 
                       RFClk.LMK.DCLK_RFDC_ADC,
                       RFClk.LMK.SDCLK_RFDC-1]:
            # Set all output multiplexers to the input for the divider
            # with duty cycle correction and half-step
            RFClk.LMK.set_output_mux(output, 1)
            RFClk.LMK.set_output_divider(output, divider)
        
            # Power up parts of the output chain
            RFClk.LMK.set_output_powerdown_state(output,
                                        disable_output=False, 
                                        disable_digital_delay=False, 
                                        disable_glitchless_halfstep=True,
                                        disable_analog_delay_glitchless=True,
                                        disable_analog_delay=True,
                                        disable_sdclk=False)
            
            # Allow the output to be synchronized
            RFClk.LMK.set_output_divider_synchronization_disable(output, False)
            
        # Enable SYNC
        RFClk.LMK.set_sync_enabled(True)

        # Set SYSREF clk to 5 MHz and power up
        RFClk.LMK.set_sysref_divider(600)
        RFClk.LMK.set_sysref_power_state(False)
        RFClk.LMK.set_sysref_digital_delay_power_state(False)
        RFClk.LMK.set_sysref_pulser_power_state(False)
        RFClk.LMK.set_sysref_global_power_state(False)

        # Configure SYSREF to allow synchronization
        RFClk.LMK.set_sysref_divider_synchronization_disable(False)

        # Configure the pulser to generate one pulse. Note: TI procedure uses
        # 2 pulses but this doesn't seem necessary, and if it's really needed
        # then that would mean you're not certain which edge actually performs
        # the reset - I guess we'll see if this ends up being necessary...
        RFClk.LMK.set_sysref_pulse_count(1)

        # Clear the SYSREF digital delay shift register
        RFClk.LMK.set_sysref_clr(True)

        # Set all the digital delay counts (DCLKoutx_DDLY_CNTH/L, SYSREF_DDLY,
        # SDCLKoutx_DDLY)
        # We won't change the default settings, any adjustment to the default
        # delays should be done here

        # Perform the sync by toggling SYNC_POL
        RFClk.LMK.set_sync_polarity(True)
        utils.sys_nanosleep(1000000)
        RFClk.LMK.set_sync_polarity(False)

        # Now that everything is sync'ed, disable synchronization on the 
        # dividers so that future SYNC pulses don't reset them
        RFClk.LMK.set_sysref_divider_synchronization_disable(True)
        for output in [RFClk.LMK.DCLK_PL, 
                       RFClk.LMK.DCLK_RFDC_DAC, 
                       RFClk.LMK.DCLK_RFDC_ADC]:
            RFClk.LMK.set_output_divider_synchronization_disable(output, True)

        # Release the reset for the SYSREF digital delay
        RFClk.LMK.set_sysref_clr(False)

        # Configure SYSREF in pulser mode
        # SYNC_MODE=3: SYNC generated by pulser when writing to the SYSREF
        #              pulse count register
        RFClk.LMK.set_sync_mode(3) 

        # Configure the SYSREF_MUX so that the SYSREF pulser drives the 
        # SYSREF/SYNC path 
        RFClk.LMK.set_sysref_mux(2) 

        # Wait a bit for everything to lock
        utils.sys_nanosleep(500000000)

    def pulse_sysref(self, count=None):
        """
        Pulse the SYSREF of the LMK04828 a given number of times. 
        Valid values for ``count`` are:

        - ``None``: SYSREF_MUX is set so that the SYSREF/SYNC path is driven
            continuously by the SYSREF clock
        - ``0``: SYSREF_MUX is set so that the SYSREF/SYNC path is driven by the
            pulser.
        - ``1, 2, 4, 8``: SYSREF_PULSE_CNT is programmed to produce the given 
            number of pulses
        """

        if count is None:
            RFClk.LMK.set_sysref_mux(3)
        elif count == 0:
            RFClk.LMK.set_sysref_mux(2)
        elif count == 1 or count == 2 or count == 4 or count == 8:
            RFClk.LMK.set_sysref_pulse_count(count)
        else:
            raise ValueError(f"Invalid SYSREF pulse setting {count}.")

        RFClk.LMK.read_reg(0x13E)
        
    def get_clock_status(self, clkin=10e6):
        """
        :param clkin: Frequency of clock provided to CLK104 module in Hz
        :type clkin: float
        :return: A dictionary containing various clocking system parameters.
        """

        d = {}
        d["clock_source"] = "external" if RFClk.LMK.get_input() == 0 else "internal"
        d["PLL1_N"] = RFClk.LMK.get_PLL1_N()
        d["input_R"] = RFClk.LMK.get_input_R(RFClk.LMK.get_input())
        d["PLL2_P"] = RFClk.LMK.get_PLL2_P()
        d["PLL2_N"] = RFClk.LMK.get_PLL2_N()
        d["PLL2_R"] = RFClk.LMK.get_PLL2_R()
        d["PLL1_out_frequency"] = clkin * d["PLL1_N"] / d["input_R"]
        d["PLL2_out_frequency"] = d["PLL1_out_frequency"] * d["PLL2_P"] * d["PLL2_N"] / d["PLL2_R"]

        # SYSREF
        d["SYSREF_power_state"] = RFClk.LMK.get_sysref_power_state()
        d["SYSREF_digital_delay_power_state"] = RFClk.LMK.get_sysref_digital_delay_power_state()
        d["SYSREF_global_power_state"] = RFClk.LMK.get_sysref_global_power_state()
        d["SYSREF_pulser_power_state"] = RFClk.LMK.get_sysref_pulser_power_state()
        d["SYSREF_divider"] = RFClk.LMK.get_sysref_divider()
        d["SYSREF_divider_sync_disabled"] = RFClk.LMK.get_sysref_divider_synchronization_disable()
        d["SYSREF_digital_delay"] = RFClk.LMK.get_sysref_digital_delay()
        d["SYSREF_mux"] = RFClk.LMK.get_sysref_mux()
        d["SYSREF_clr"] = RFClk.LMK.get_sysref_clr()
        
        # SYNC 
        d["SYNC_MODE"] = RFClk.LMK.get_sync_mode()
        d["SYNC_POL"] = RFClk.LMK.get_sync_polarity()
        d["SYNC_EN"] = RFClk.LMK.get_sync_enabled()

        # DCLKout information
        for channel,name in [(RFClk.LMK.DCLK_PL,"PL"), 
                             (RFClk.LMK.DCLK_RFDC_ADC, "ADC_ref"), 
                             (RFClk.LMK.DCLK_RFDC_DAC, "DAC_ref"), 
                             (RFClk.LMK.DCLK_LMX_ADC, "ADC_LMX"), 
                             (RFClk.LMK.DCLK_LMX_DAC, "DAC_LMX"),
                             (RFClk.LMK.SDCLK_RFDC-1, "RFDC")]:
            # Settings shared by the channel and its SDClk
            pd = RFClk.LMK.get_output_powerdown_state(channel)
            d[f"{name}_digital_delay_powerdown"] = bool(pd & (1 << 7))
            d[f"{name}_digital_glitchless_halfstep_powerdown"] = bool(pd & (1 << 6))
            d[f"{name}_analog_glitchless_halfstep_powerdown"] = bool(pd & (1 << 5))
            d[f"{name}_analog_delay_powerdown"] = bool(pd & (1 << 4))
            d[f"{name}_IDL"] = RFClk.LMK.get_input_drive_level_increased(channel)
            d[f"{name}_ODL"] = RFClk.LMK.get_output_drive_level_increased(channel)

            # DCLK channel settings
            d[f"{name}_dclkout_powerdown"] = bool(pd & (1 << 3))
            d[f"{name}_dclk_divider"] = RFClk.LMK.get_output_divider(channel)
            d[f"{name}_dclk_frequency"] = d["PLL2_out_frequency"] / d[f"{name}_dclk_divider"]
            drive = RFClk.LMK.get_drive(channel)
            d[f"{name}_dclk_drive"] = f"{drive} ({RFClk.LMK.drive_to_string(drive)})"
            d[f"{name}_dclk_mux"] = RFClk.LMK.get_output_mux(channel)
            d[f"{name}_dclk_analog_delay"] = RFClk.LMK.get_output_analog_delay(channel)
            d[f"{name}_dclk_digital_delay"] = RFClk.LMK.get_output_digital_delay(channel)
            d[f"{name}_dclk_sync_disabled"] = RFClk.LMK.get_output_divider_synchronization_disable(channel)
            
            # SDCLK channel settings
            d[f"{name}_sdclkout_powerdown"] = bool(pd & (1 << 0))
            d[f"{name}_sdclkout_analog_delay_enabled"] = RFClk.LMK.get_sdclk_analog_delay_enabled(channel+1)
            drive = RFClk.LMK.get_drive(channel+1)
            d[f"{name}_sdclk_drive"] = f"{drive} ({RFClk.LMK.drive_to_string(drive)})"
            d[f"{name}_sdclk_mux"] = RFClk.LMK.get_sdclk_mux(channel+1)
            d[f"{name}_sdclk_analog_delay"] = RFClk.LMK.get_sdclk_analog_delay(channel+1)
            d[f"{name}_sdclk_digital_delay"] = RFClk.LMK.get_sdclk_digital_delay(channel+1)
            
        d["clk_wiz_locked"] = PSGPIO.sysfs_read(self._clk_wiz_locked)
                        
        return d

    def align_tile_latencies(self):
        """
        Align the latencies of all tiles by measuring the latency through
        all interface FIFOs. Delays are then applied so that the total latency
        of all tiles is equal to that of the slowest. This method uses the
        RFDC Multi-Tile Synchronization (MTS) routines.
        """

        # Initialize MTS data structures
        rfdc.mts_init()

        # Enable continuous SYSREF clock
        logger.debug("Enabling continuous SYSREF")
        self.pulse_sysref()

        # Carry out the synchronization
        logger.debug("Synchronizing...")
        result = rfdc.mts_sync()
        logger.debug("Synchronization completed")

        # Turn off SYSREF
        self.pulse_sysref(0)
        logger.debug("SYSREF disabled")

        utils.sys_nanosleep(200000000)

        return result
    
    def update_ncos_synchronized(self):
        """
        Synchronously update the frequency and/or phase of multiple NCOs 
        following a series of calls to :meth:`update_nco_frequency`, 
        :meth:`update_nco_phase`, and/or :meth:`reset_nco_phase`.

        Note that before calling this function, the tiles must be aligned by 
        calling ``self.align_tile_latencies`` and each channel passed in must 
        have had its NCO configured for synchronous updates by calling
        ``<channel>.configure_nco(update_source="sysref")``.
        """

        # Carry out a synchronized NCO update
        self.pulse_sysref(1)

        # Carry out a synchronized NCO update
        # self.pulse_sysref(1)
            
        # Wait a moment so that the sysref will have actually happened
        # TODO: find a way to check this. if it exists it's not documented
        # until then, we'll sleep for just a bit; 50us seems nice
        utils.sys_nanosleep(5000)

    def load(self, inp: Union[dict[str,list[int]], str, None] = None) -> None:
        """
        Loads assembled programs into memory. If the input argument is a dict,
        it must have the format as produced by assemble(). If the input is a str,
        an assembled JSON file is loaded from the directory specified by it. 
        If the input is None, the data is loaded from an assembled JSON in the 
        current working directory.
        """

        if inp is None or isinstance(inp, str):
            filename = os.path.join(inp, "assembled.log") if inp is not None else "assembled.log"
            if not os.path.exists(filename):
                raise ValueError(f"Assembled JSON not found at {filename}")
            with open(filename, "r") as file:
                inp = json.load(file)
        elif not isinstance(inp, dict):
            raise TypeError(f"Invalid type of input data {type(inp)}")

        for segment,data in inp.items():
            region_str,offset_str = segment.split("@")
            offset = int(offset_str, base=16)

            if region_str.startswith("seq"):
                buffer = self._sequencer_instruction_memory
                buffer_name = "sequencer instruction"
            else:
                raise ValueError(f"Unrecognized segment {segment}")
            
            assembled_bin = unhexlify(str.encode(data, "ascii"))
            logger.debug(f"Loading {len(assembled_bin)} bytes into {buffer_name} memory at offset {offset}")
            buffer[offset:offset+len(assembled_bin)] = assembled_bin

    def configure_stream(self, configuration: StreamConfiguration):
        """
        Configure the stream processing path according to a stream description.
        
        :param stream: Stream configuration to apply
        :type stream: :class:`StreamConfiguration`
        """
        self._stream_processing_path_input_switch.connect(configuration.input_switch_slave, 
                                                            configuration.input_switch_master)
        
        if configuration.adc_switch_master is not None:
            self._ADC_input_switch.connect(configuration.adc_switch_slave, 
                                            configuration.adc_switch_master)
    
    def attach(self):
        """
        Maps system memory and connects to hardware drivers.
        """

        self._mem_file = os.open("/dev/mem", os.O_SYNC | os.O_RDWR)
        self._mem_maps = []
            
        # Connect to the RFDC driver and initialize
        rfdc.attach()
        utils.attach()
        RFClk.init(self._firmware["ps_gpio"]["sysfs_offset"] + self._firmware["ps_gpio"]["clk104_spi0"])

        self._sequencer_instruction_memory = self._attach_memory(
            address=self._firmware["sequencer_instruction_memory"]["address"],
            size=self._firmware["sequencer_instruction_memory"]["size_bits"] // 8,
            return_map=True)  
        
        self._stream_processing_path_input_switch = AXISSwitch()
        self._ADC_input_switch = AXISSwitch()

        self._ADC_input_switch.attach(self._attach_memory(
            address=self._firmware["stream_processing_path"]["adc_input_switch"]["axi_address"], 
            size=self._firmware["stream_processing_path"]["adc_input_switch"]["axi_size_bits"] // 8,
            dtype=np.uint32))
        
        self._stream_processing_path_input_switch.attach(self._attach_memory(
            address=self._firmware["stream_processing_path"]["input_switch"]["axi_address"], 
            size=self._firmware["stream_processing_path"]["input_switch"]["axi_size_bits"] // 8,
            dtype=np.uint32))
            
        # Connect to the GPIO registers
        self._psgpio_mem = self._attach_memory(0xFF0A0000, 0x400, dtype=np.uint32)
            
        # Configure and connect to the sysfs interface for various GPIO        
        self._sequencer_nrst = self._firmware["ps_gpio"]["sysfs_offset"] + self._firmware["ps_gpio"]["sequencer_nrst"]
        PSGPIO.sysfs_export(self._sequencer_nrst)
        PSGPIO.sysfs_set_direction(self._sequencer_nrst, "out")
        PSGPIO.sysfs_write(self._sequencer_nrst, 0)

        self._ddr4_c0_sys_rst_gpio = self._firmware["ps_gpio"]["sysfs_offset"] + self._firmware["ps_gpio"]["ddr4_c0_sys_rst"]           
        PSGPIO.sysfs_export(self._ddr4_c0_sys_rst_gpio)
        PSGPIO.sysfs_set_direction(self._ddr4_c0_sys_rst_gpio, "out")
        PSGPIO.sysfs_write(self._ddr4_c0_sys_rst_gpio, 0)

        self._ddr4_c1_sys_rst_gpio = self._firmware["ps_gpio"]["sysfs_offset"] + self._firmware["ps_gpio"]["ddr4_c1_sys_rst"]            
        PSGPIO.sysfs_export(self._ddr4_c1_sys_rst_gpio)
        PSGPIO.sysfs_set_direction(self._ddr4_c1_sys_rst_gpio, "out")
        PSGPIO.sysfs_write(self._ddr4_c1_sys_rst_gpio, 0)

        self._ddr4_c0_cal_complete_gpio = self._firmware["ps_gpio"]["sysfs_offset"] + self._firmware["ps_gpio"]["ddr4_c0_cal_complete"]           
        PSGPIO.sysfs_export(self._ddr4_c0_cal_complete_gpio)
        PSGPIO.sysfs_set_direction(self._ddr4_c0_cal_complete_gpio, "in")

        self._ddr4_c1_cal_complete_gpio = self._firmware["ps_gpio"]["sysfs_offset"] + self._firmware["ps_gpio"]["ddr4_c1_cal_complete"]           
        PSGPIO.sysfs_export(self._ddr4_c1_cal_complete_gpio)
        PSGPIO.sysfs_set_direction(self._ddr4_c1_cal_complete_gpio, "in")
        
        self._sequencer_done = self._firmware["ps_gpio"]["sysfs_offset"] + self._firmware["ps_gpio"]["sequencer_done"]          
        PSGPIO.sysfs_export(self._sequencer_done)
        PSGPIO.sysfs_set_direction(self._sequencer_done, "in")

    def _attach_resource(self, resource_manager: ManagedMemory):
        """
        Maps the memory associated with a managed resource in the physical 
        address space of the hardware. Instances of ``memoryview`` are assigned
        to the resource instances under the attribute ``memory``.
        
        :param resource_manager: Resource with instances to be mapped
        :type resource_manager: :class:`ManagedResource`
        :param mem_cast: The memory type to which the view should be casted,
            as indicated by a ``struct`` format character.
        :type mem_cast: str, optional
        """

        if not isinstance(resource_manager, ManagedMemory):
            raise TypeError(f"Only ManagedMemory objects can be attached; received {resource_manager}")

        logger = logging.getLogger("acadia")
        logger.debug(f"Attaching resource manager {resource_manager} at"
                        f" address 0x{resource_manager._base_address:010X}"
                        f" ({resource_manager._allocation_limit} bytes)")

        m = mmap.mmap(self._mem_file, 
            resource_manager._allocation_limit, 
            mmap.MAP_SHARED, 
            mmap.PROT_READ | mmap.PROT_WRITE, 
            0, 
            resource_manager._base_address)
        
        self._mem_maps.append(m)
        resource_manager.attach(m)

        # Also stash some numpy arrays in the instances for easier use later
        for inst in resource_manager.instances:
            array_interface = inst.__array_interface__
            inst._array = np.frombuffer(
                array_interface["data"], 
                dtype=np.dtype(array_interface["typestr"]),
                count=inst.size,
                offset=array_interface["offset"]).reshape(inst.shape)
        
    def _attach_memory(self, address, size, dtype=np.uint8, return_map=False):
        """
        Maps a region of memory in the physical address space of the hardware.
        
        :param address: Physical address to map
        :type address: int
        :param size: Size of the space to map in bytes
        :type size: int
        """

        logging.getLogger("acadia").debug(f"Attaching memory of size {size}"
                                            f" bytes at address 0x{address:010X}"
                                            f" with dtype {dtype}")

        m = mmap.mmap(self._mem_file, 
            size, 
            mmap.MAP_SHARED, 
            mmap.PROT_READ | mmap.PROT_WRITE, 
            0, 
            address)
        self._mem_maps.append(m)
        
        if return_map:
            return m
        
        return np.frombuffer(m, dtype=dtype)

    def detach(self):
        """
        Unmaps all system memory.
        """

        for m in self._mem_maps:
            m.close()
    
class Acadia(Compiler):
    """
    A class that implements system-wide commands for the Acadia hardware.
    """
    
    def __init__(self, firmware: dict = None):  
        super().__init__(Firmware(firmware if firmware is not None else CONFIG_200))
        
        self.platform = HardwarePlatform(self._firmware)

        self._previous_run_time = 0

        self._create_cache()
        self._create_dac_arrays()
        self._create_cmacc_kernel_arrays()
        self._create_pl_ddr_arrays()
        self._create_ps_ddr_arrays()
        self._create_ocm_arrays()
        self._create_zdma()
        self._create_channels()
        
    def attach(self):
        """
        Maps system memory and connects to hardware drivers.
        """

        self.platform.attach()
        
        self.platform._attach_resource(self.CacheArray)
        self.platform._attach_resource(self.OCMArray)
        
        for dac_mem in self.DACArray:
            self.platform._attach_resource(dac_mem)
            
        for cmacc_kernel_mem in self.CMACCKernelArray:
            self.platform._attach_resource(cmacc_kernel_mem)
                
        self.platform._attach_resource(self.PLDDR0Array)
        self.platform._attach_resource(self.PLDDR1Array)
        self.platform._attach_resource(self.PSDDRArray)

        # Connect to the PS GDMA
        for instance in self._ZDMA.instances:
            instance.attach(self.platform._attach_memory(
                address=0xFD50_0000 + (instance._resource_id*0x1_0000),
                size=0x1_0000))

    def DAC(self, num: Union[int, str]) -> Channel:
        """
        :return: a :class:`Channel` representing a DAC.
        :rtype: :class:`Channel`
        """

        return self._DAC_channels[int(num)]
    
    def ADC(self, num: Union[int, str]) -> Channel:
        """
        :return: a :class:`Channel` representing an ADC.
        :rtype: :class:`Channel`
        """

        return self._ADC_channels[int(num)]
    
    def channel(self, specifier: Union[str, Channel, None]) -> Channel:
        """
        Obtain a channel object via a string specifier of the form "DACxx"
        or "ADCxx".
        """

        if specifier is None or isinstance(specifier, Channel):
            return specifier
        
        if not isinstance(specifier, str):
            raise TypeError(f"Channel specifier must be a string;"
                            f" received {specifier}")
        
        m = re.match("(ADC|DAC)([0-9]+)", specifier)
        if m is None:
            raise ValueError(f"Unable to parse channel specifier {specifier}")
        
        channel_type, num = m.groups()
        if channel_type == "ADC":
            return self.ADC(num)
        
        return self.DAC(num)

    def memory_region(self, 
                        specifier: Union[Channel, ManagedMemory, np.ndarray, str, StreamConfiguration, None]) -> callable:
        """
        Retrieve a memory region for this instance from a specifier object. The
        returned object will always be a callable that can accept the arguments 
        "shape" and "dtype" in order to allocate memory in the desired region.
        
        Valid options for ``specifier`` and the corresponding returned regions 
        are:

        - A :class:`Channel` object for a DAC: The waveform memory allocator 
            for that channel is returned.

        - A :class:`StreamConfiguration` for a CMACC module: The kernel memory
            for that CMACC module is returned.

        - A string of the form ``"DACxx"``: The waveform memory allocator for that
            channel is returned.

        - ``"plddr"`` or ``"plddr0"``: The memory allocator for channel 0 of
            the PL DDR is returned.

        - ``"plddr1"``: The memory allocator for channel 1 of the PL DDR is 
            returned.

        - ``"cache"``: The memory allocator for the sequencer-PS shared cache
            is returned.

        - ``"ocm"``: The memory allocator for the region of PS on-chip memory
            (OCM) is returned.

        - ``"numpy"``: An allocator that creates a numpy array in the memory
            space of the running process is returned.
        """
        if specifier is None or isinstance(specifier, (ManagedMemory, np.ndarray)):
            return specifier
        
        if isinstance(specifier, Channel) and specifier.is_dac:
            return self.DACArray[specifier.num()]
        
        if isinstance(specifier, StreamConfiguration) and specifier.module == "cmacc":
            return self.CMACCKernelArray[specifier.module_resource._resource_id]
        
        if not isinstance(specifier, str):
            raise TypeError(f"Unable to convert object into memory region: {specifier}")
        
        # Check whether it's a string of a channel
        m = re.match("DAC([0-9]+)", specifier)
        if m is not None:
            channel_num = int(m.groups()[0])
            return self.DACArray[channel_num]
        
        s = str.lower(specifier)
        
        if s == "plddr0" or s == "plddr":
            return self.PLDDR0Array
        
        if s == "plddr1":
            return self.PLDDR1Array
        
        if s == "cache":
            return self.CacheArray
        
        if s == "ocm":
            return self.OCMArray
        
        if s == "numpy":
            return np.empty
        
        raise ValueError(f"Unable to parse memory region specifier string: {specifier}")

    def create_waveform_memory(self,
                            channel: Channel,
                            length: Union[int, float, np.ndarray] = None,
                            decimation: int = 1,
                            region: Union[Channel, ManagedMemory, StreamConfiguration, str, None] = None) -> WaveformMemory:
        """
        Allocate a waveform. This function allows for a few different signatures; 
        the first argument is always a :class:`Channel` object. 

        The argument ``length`` determines the size of the allocated memory:

        - If a ``float``, this should contain the length
            of the waveform in seconds. The corresponding amount of memory will
            be allocated, and potentially reduced by a decimation factor 
            (if provided). Decimation is allowed for ADC channels but not for DAC channels.

        - If a numpy array with a complex or float dtype, the waveform is 
            allocated so that the data in the array could be stored after 
            being converted to samples. The shape of the resulting waveform 
            is chosen to match the argument. Decimation may not be provided.

        - If a numpy array with an integer dtype, the argument is assumed to
            contain the sample data that will eventually be stored in the 
            waveform. The last dimension of the array must be of length 2.
            Note that this does not store the sample data in any way; it just
            uses it to determine the shape of array that must be allocated. 
            Decimation may not be provided.

        - If ``None``, then a single sample for a decimated waveform is created.
            ``decimation`` must be set to 0.
                
        :param channel: Channel for the waveform
        :type channel: :class:`Channel`
        :param length: The length of the waveform; see description above
        :type length: float, np.ndarray
        :param decimation: Decimation for ADC waveforms
        :type decimation: int
        :param region: The memory region in which the WaveformMemory is stored
        """
        #################################################################
        # Start by validating the provided parameters
        #################################################################

        channel = self.channel(channel)

        # The region must be determined here
        region = self.memory_region(region)

        # If we couldn't determine the region from the provided parameter
        # and the channel is a DAC, try again to get the channel's dedicated
        # waveform memory region
        if region is None and channel.is_dac:
            region = self.memory_region(channel)

        # By this point we need to have determined a region, so throw an
        # error if we couldn't
        if region is None:    
            raise ValueError(f"Unable to determine memory allocation region.")
        
        if decimation is None:
            decimation = 1
        elif np.issubdtype(type(decimation), int) or (np.issubdtype(type(decimation), float) and round(decimation) == round(decimation, 1)):
            decimation = int(round(decimation))
        else:
            raise TypeError(f"Decimation must be an integer;"
                                    f" received {decimation}")
        
        if channel.is_dac and decimation != 1:
            raise ValueError(f"Decimation must be 1 for DAC channels.")
        
        if decimation != 1 and decimation % 4 != 0:
            raise ValueError(f"Decimation may only be 0, 1, or a multiple of 4"
                                f" (received {decimation})")

        dtype = "<i2" if (decimation == 1 or region in self.CMACCKernelArray) else "<i4"

        ##############################################################################
        # Convert provided lengths in time units into sample lengths and memory sizes
        ##############################################################################

        # Figure out how many samples will be processed at the channel interface
        if channel.is_dac:
            # All channels use 32 bits per sample at the FIFO, so we can infer this directly from the tile config
            channel_samples_per_cycle = self._firmware["rfdc"]["dac"]["channel_interface_width"][channel.num()] // 32
        else:
            # The source is either an ADC channel or a location in memory,
            # both of which must have interface widths equal to the path width
            channel_samples_per_cycle = self._firmware["stream_processing_path"]["width"] // 32

        if length is None:
            if decimation != 0:
                raise ValueError(f"Decimation must be 0 when length is None (found {decimation})")
            
            shape = 1
            logger.debug(f"Allocating single decimated sample for channel {channel}")

        elif np.issubdtype(type(length), float):
            # Length of waveforms in seconds
            if length <= 0:
                raise ValueError(f"Length of a waveform must be positive (received {length})")
            
            length_cycles = self.seconds_to_cycles(length)

            # The number of samples either entering or exiting the channel's FIFO
            channel_samples = length_cycles * channel_samples_per_cycle

            if channel.is_dac:
                shape = channel_samples
                logger.debug(f"Converted waveform for {channel} with length {length} seconds"
                        f" into {shape} samples ({length_cycles} cycles "
                        f" * {channel_samples_per_cycle} samples per cycle")

            else:
                if decimation == 0:
                    decimation = channel_samples

                elif channel_samples % decimation != 0:
                    raise ValueError(f"Number of input samples ({channel_samples})"
                                    f" is not a multiple of the decimation ({decimation}) ")
                
                shape = channel_samples // decimation
                
                logger.debug(f"Converted waveform for {channel} with length {length} seconds"
                            f" into {shape} samples ({length_cycles} cycles"
                            f" * {channel_samples_per_cycle} input samples per cycle"
                            f" // {decimation} input samples per output sample)")

        elif isinstance(length, np.ndarray):
            # When decimation is not 1, we don't have enough information to determine
            # how long in time the waveform is
            if decimation != 1:
                raise ValueError(f"When specifying a waveform size with a numpy"
                                    f" array, decimation must be 1.")

            if length.dtype.kind == 'f' or length.dtype.kind == 'c':
                # Convert float arrays to complex
                shape = length.shape

            elif length.dtype.kind == 'i':
                if length.shape[-1] != 2:
                    raise ValueError(f"WaveformMemory objects specified by numpy arrays must"
                                    f" have a shape in which the last dimension"
                                    f" is of length 2 (received array with shape"
                                    f" {length.shape})")

                # Because WaveformMemory objects automatically add the last dimension,
                # only include the shape up to that
                shape = shape[:-1]
            
            else:
                raise TypeError(f"WaveformMemory objects specified by numpy arrays must have"
                                f" float, complex, or integer dtypes (received"
                                f" dtype {length.dtype})")

            if shape[-1] % channel_samples_per_cycle != 0:
                raise ValueError(f"Number of waveform samples in last dimension of provided array"
                                f" (full shape {shape}) is not a multiple of the number of samples per"
                                f" cycle ({channel_samples_per_cycle}).")

        else:
            raise TypeError(f"WaveformMemory length must be specified as a float"
                            f" or as a numpy array (received type {type(length)}).")
        
        ############################################################################################
        # We now know the waveform time in cycles and size in samples, so create the waveform array
        ############################################################################################

        logger.debug(f"Allocating WaveformMemory with dtype {dtype} and shape"
                        f" {shape} samples")

        return WaveformMemory(shape=shape, dtype=dtype, resource_allocator=region)

    def schedule_dac_waveform(self, 
                            waveform: WaveformMemory, 
                            flag: bool = False,
                            stretch_length: Union[float, Symbol, Operation] = None,
                            stretch_length_is_minus_one: bool = False):
        """
        Schedule a waveform on a DAC channel's DMA.

        The channel to stream is inferred from the provided WaveformMemory object.

        The waveform can be optionally "stretched". Stretching refers to playing the first half of a waveform,
        then repeating only the sample in the middle for some length of time,
        then playing the second half. This creates a "flat top" on the
        signal. When this is not ``None``, three DMA commands are generated,
        corresponding to the sequence described above. 
        
        In reality, the DMA doesn't repeat the sample in the middle, it 
        parks at the memory address in the middle of the waveform. Because the 
        waveform memory issues multiple samples per cycle, it's actually a 
        sequence of a few samples that are repeated. It's assumed that the 
        waveform memory has been correctly populated so as to produce the 
        correct behavior.
        
        :param waveform: Signal to stream
        :type waveform: :class:`WaveformMemory`
        :param flag: The value of the DMA flag output for the DMA command(s) 
            generated.
        :type flag: bool
        :param stretch_length: Length of time added to waveform; see :meth:`_convert_length` for details.
        :type stretch_length: float, Symbol, Operation, Register, DSP
        :param stretch_length_is_minus_one: If ``True``, the provided length is understood 
            to be one less than the actual length to be included in the command. 
        :type stretch_length_is_minus_one: bool
        """
        if not isinstance(waveform, WaveformMemory):
            raise TypeError("Only waveforms associated with a channel may be scheduled.")

        if waveform._resource is None:
            raise ValueError("Cannot schedule waveform without resource.")
        
        if not isinstance(waveform._resource, tuple(self.DACArray)):
            raise TypeError("Waveforms to be scheduled for DAC channels must be located in DAC waveform memory.")

        # Extract the channel from the waveform region
        channel = None
        for idx,t in enumerate(self.DACArray):
            if isinstance(waveform._resource, t):
                channel = self.DAC(idx)
                break
        
        if channel is None:
            raise TypeError(f"Unable to extract DAC channel from DACArray instance")

        super().schedule_dac_waveform(channel, waveform, flag, stretch_length, stretch_length_is_minus_one)

    def assign_cmacc_kernel(self,
                            configuration: StreamConfiguration,
                            kernel: Union[np.ndarray, float, None, WaveformMemory] = None) -> WaveformMemory:
        """
        Configure a CMACC to use kernel and allocate memory in the CMACC kernel 
        memory if not already allocated.
        
        The CMACC kernel pointer start and end register will be written so that 
        the CMACC uses a kernel determined by the ``kernel`` parameter: 
        
        - If this is a numpy array, its shape information 
            is used in order to determine the size of the kernel. A new kernel 
            memory object is allocated and returned. 
            
        - If this is a WaveformMemory whose region is the kernel memory for the source Channel, 
            no new kernel will be allocated.
            
        - If this is a WaveformMemory whose region is not the kernel memory 
            for the source Channel, a new kernel will be allocated with a
            matching number of samples. 
            
        - If this is a float, this should be the length in seconds of a new kernel 
            to be allocated. 
            
        - If ``None``, a single-element kernel is newly allocated to allow for 
            boxcar accumulation. 

        :returns: The kernel assigned, which may or may not be newly allocated.
        :rtype: WaveformMemory
        """

        if not isinstance(configuration, StreamConfiguration):
            raise TypeError(f"CMACC stream must be provided;"
                            f" received object of type {type(configuration)}.")

        if configuration.module != "cmacc":
                raise TypeError(f"The StreamConfiguration provided to"
                                f" configure_cmacc must represent a"
                                f" CMACC module (received configuration for module"
                                f" type {configuration.module})")

        kernel_type = self.CMACCKernelArray[configuration.module_resource._resource_id]
        super().assign_cmacc_kernel(configuration, kernel, kernel_type)

    def update_nco_frequency(self, channel: Channel, frequency: float):
        """
        Update the NCO frequency. If called in a Sequencer context, this will
        update the RFDC through the bus; otherwise, it will be updated via a
        driver call.

        :param channel: Channel to update
        :type channel: :class:`Channel`
        :param frequency: Frequency in Hz
        :type frequency: float
        """     
        
        if self._active_sequencer is not None:    
            super().update_nco_frequency(channel, frequency)
        else:
            frequency_word = channel.frequency_to_nco_word(frequency)
            channel.set_nco_frequency_word(frequency_word)
    
    def update_nco_phase(self, channel: Channel, phase: float):
        """
        Set the NCO phase offset to the given value.

        :param phase: Phase in radians
        :type phase: float
        """

        if self._active_sequencer is not None:
            super().update_nco_phase(channel, phase)
        else:
            phase_word = channel.phase_to_nco_word(phase)
            channel.set_nco_phase_word(phase_word)

    def reset_nco_phase(self, channel: Channel):
        """
        Reset the value of the NCO phase accumulator.
        """

        if self._active_sequencer is not None:
            super().reset_nco_phase()
        else:
            channel.reset_nco_phase()

    def update_ncos_synchronized(self):
        self.platform.update_ncos_synchronized()

    def align_tile_latencies(self):
        self.platform.align_tile_latencies()
    
    def sequencer_clock_frequency(self) -> float:
        """
        :return: The clock frequency of the sequencer (and correspondingly 
            the frequency of the RF tile interface) in Hz
        :rtype: float
        """
        return self._firmware["clocks"]["CLK104_PL_CLK"]

    def load(self, inp: Union[dict[str,list[int]], str, None] = None) -> None:
        self.platform.load(inp)
    
    def run(self, configure_streams: bool = True, block: bool = True, minimum_delay: int = 0):
        """
        Run a sequence on Acadia hardware.
        
        :param configure_streams: If ``True``, the streams of the stream processing
            path will be configured before running the sequencer. 
        :type configure_streams: bool
        :param block: If `True`, execution will block until the sequencer
            signals completion.
        :type block: bool
        :param minimum_delay: The minimum amount of time (in nanoseconds) that must have
            elapsed since the sequencer last completed its execution. If not satisfied,
            this function will block until the minimum delay is met. The exact delay time 
            is only guaranteed to be longer than the specified delay, but is may be longer
            and may differ from call to call. Note that the last
            completion time is noted by :meth:`complete`; if `block=False`, :meth:`complete` 
            must be called manually in order to correctly timestamp the execution completion
            time.
        :type minimum_delay: int
        """

        if configure_streams:
            # Disconnect all of the switch ports so that they can be properly assigned
            # (If we don't disconnect a previous connection, it may not be properly applied
            # since assignment priority is determined by master number, not assignment order;
            # see the description of the MI_MUX registers in the AXI4-Stream Switch IP)
            self.platform._stream_processing_path_input_switch.disconnect()
            self.platform._ADC_input_switch.disconnect()
            for cfg in self._stream_configurations:
                self.platform.configure_stream(cfg)
                
        # Wait for until a required delay, if any
        while(utils.clock_monotonic_ns() - self._previous_run_time < minimum_delay):
            utils.sys_nanosleep(10000)
        
        utils.sequencer_halt_and_reset()
        utils.sequencer_run()
        
        if block:
            self.complete()

    def complete(self):
        """
        Wait for the sequencer to complete its execution.
        """
        utils.sequencer_complete()
        self._previous_run_time = utils.clock_monotonic_ns()

    def configure_clocks(self, reference="internal"):
        self.platform.configure_clocks(self.sequencer_clock_frequency(), reference=reference)

    
    # -------------- INTERNAL UTILITIES ----------- #
            
    def _create_cache(self):
        def _cache_getitem(cache_self, key):            
            if self._active_sequencer is not None:
                base_address = self._firmware.sequencer_bus_decoder["cache"].address().value()
                return self._active_sequencer.bus_read(base_address + cache_self.index + key, 
                                     latency=self._bus_latency("cache"))
            else:
                if cache_self.__array_interface__ is None:
                    raise AttributeError(f"Attempted to get item from unattached memory.")
                return cache_self._array[key]
            
        def _cache_setitem(cache_self, key, value):
            if self._active_sequencer is not None:
                base_address = self._firmware.sequencer_bus_decoder["cache"].address().value()
                self._active_sequencer.bus_write(address=base_address + cache_self.index + key,
                               data=value,
                               comment=f"Write to cache address {key}")
            else:
                if cache_self.__array_interface__ is None:
                    raise AttributeError(f"Attempted to set item of unattached memory.")
                cache_self._array[key] = value
        
        self.CacheArray = ManagedMemory("CacheArray", 
            (), 
            {"OPERATORS": [], 
             "__getitem__": _cache_getitem, 
             "__setitem__": _cache_setitem},
            base_address=self._firmware["sequencer_cache_memory"]["address"],
            alignment=4,
            memory_size=self._firmware["sequencer_cache_memory"]["size_bits"] // 8,
            getset=None)
        
    def _create_dac_arrays(self):
        self.DACArray = [ManagedMemory(f"DAC{i}Array", 
            (), 
            {"OPERATORS": []},
            base_address=(self._firmware[f"dac_tile{i // 4}_sample_memory"]["address"] 
                               + (i % 4)*(self._firmware[f"dac_tile{i // 4}_sample_memory"]["size_bits"] // 8)),
            alignment=self._firmware["rfdc"]["dac"]["channel_interface_width"][i] // 8,
            memory_size=self._firmware[f"dac_tile{i // 4}_sample_memory"]["size_bits"] // 8,
            getset=None) for i in range(self._firmware.NUM_DACS)]
        
    def _create_cmacc_kernel_arrays(self):
        self.CMACCKernelArray = [ManagedMemory(f"CMACC{i}KernelArray", 
            (), 
            {"OPERATORS": []},
            base_address=(self._firmware["stream_processing_path"]["cmacc_kernel_memory_controller"]["base_address"] 
                               + i*(self._firmware._max_cmacc_memory * 32 // 8)),
            alignment=4,
            memory_size=self._firmware._max_cmacc_memory * 32 // 8) for i in range(self._firmware._num_cmaccs)]
        
    def _create_pl_ddr_arrays(self):            
        self.PLDDR0Array = ManagedMemory(f"PLDDR0Array", 
            (),
            {"OPERATORS": []},
            base_address=self._firmware["memory"]["ddr4_c0"]["address"],
            memory_size=self._firmware["memory"]["ddr4_c0"]["size_bits"] // 8)
        
        self.PLDDR1Array = ManagedMemory(f"PLDDR1Array", 
            (), 
            {"OPERATORS": []},
            base_address=self._firmware["memory"]["ddr4_c1"]["address"],
            memory_size=self._firmware["memory"]["ddr4_c1"]["size_bits"] // 8)
        
    def _create_ps_ddr_arrays(self):
        self.PSDDRArray = ManagedMemory(f"PSDDRArray", 
            (),
            {"OPERATORS": []},
            base_address=0x8_0000_0000,
            memory_size=2**30)
        
    def _create_ocm_arrays(self):
        self.OCMArray = ManagedMemory(f"OCMArray", 
            (), 
            {"OPERATORS": []},
            base_address=0xFFFC_0000,
            memory_size=2**18)
        
    def _create_zdma(self):
        def zdma_postinit(zdma_self):
            zdma_self.fci_bus_address = self._firmware.sequencer_bus_decoder["zdma_controller"].address().value()
            zdma_self.channel = zdma_self._resource_id
            super(zdma_self).__post_init__()
        
        self._ZDMA = ManagedResource("ZDMAResource", 
                                         (ZDMA,), 
                                         {"__post_init__": zdma_postinit,
                                          "OPERATORS": []},
                                         allocation_limit=8)
        
    def _create_channels(self):
        # Create channel objects that abstract the channels of this board
        # so that when parameters are updated, everything that depends on
        # the channel receives the update
        self._DAC_channels = []
        self._ADC_channels = []
        for tile in range(4):
            for block in range(4):
                # By default, the sample rate will be configured to be zero. when we attach it will be read
                dac_channel = Channel(tile=tile, block=block, is_dac=True, 
                    interface_sample_frequency = (self._firmware["clocks"]["CLK104_PL_CLK"]
                                                          * self._firmware["rfdc"]["dac"]["channel_interface_width"][tile*4 + block] // 32),
                    interface_width_bytes = self._firmware["rfdc"]["dac"]["channel_interface_width"][tile*4 + block] // 8)
                self._DAC_channels.append(dac_channel)
                
                adc_channel = Channel(tile=tile, block=block, is_dac=False,
                    interface_sample_frequency = (self._firmware["clocks"]["CLK104_PL_CLK"]
                                                          * self._firmware["rfdc"]["adc"]["channel_interface_width"][tile*4 + block] // 32),
                    interface_width_bytes = self._firmware["rfdc"]["adc"]["channel_interface_width"][tile*4 + block] // 8)
                
                self._ADC_channels.append(adc_channel)
    
----------------------------------------------------------------------------------
-- Company: Yale University
-- Engineer: William Kalfus
-- 
-- Create Date: 10/27/2024 03:36:24 PM
-- Design Name: acadia
-- Module Name: acadia_pinmux - rtl
-- Project Name: acadia
-- Target Devices: ZCU216
-- Tool Versions: 
-- Description: 
--    Module for routing various I/O interfaces from the PS and the 
--    sequencer's bus to physical pins.
-- 
-- Dependencies: 
-- 
-- Revision:
-- Revision 0.01 - File Created
-- Additional Comments:
-- 
----------------------------------------------------------------------------------

library IEEE;
use IEEE.STD_LOGIC_1164.ALL;
use IEEE.NUMERIC_STD.ALL;

library UNISIM;
use UNISIM.vcomponents.all;

entity acadia_pinmux is
    generic (
        AXI_ADDRESS_BITS : positive := 32
    );
    port (
        -- AXI-lite configuration port
        s_axi_aclk    : in  std_logic;
        s_axi_aresetn : in  std_logic;
        
        -- AXI write address
        s_axi_awaddr  : in  std_logic_vector(AXI_ADDRESS_BITS-1 downto 0);
        s_axi_awvalid : in  std_logic;
        s_axi_awready : out std_logic; 

        -- AXI write
        s_axi_wdata   : in  std_logic_vector(31 downto 0);
        s_axi_wstrb   : in  std_logic_vector(3 downto 0);
        s_axi_wvalid  : in  std_logic;
        s_axi_wready  : out std_logic;

        -- AXI write response
        s_axi_bresp   : out std_logic_vector(1 downto 0);
        s_axi_bvalid  : out std_logic;
        s_axi_bready  : in  std_logic;

        -- AXI read address
        s_axi_araddr  : in  std_logic_vector(AXI_ADDRESS_BITS-1 downto 0);
        s_axi_arready : out std_logic;
        s_axi_arvalid : in  std_logic;

        -- AXI read
        s_axi_rdata   : out std_logic_vector(31 downto 0);
        s_axi_rresp   : out std_logic_vector(1 downto 0);
        s_axi_rvalid  : out std_logic;
        s_axi_rready  : in  std_logic;

        -- Pinmux masters --

        -- Sequencer GPIO --
        sequencer_gpio_i : out std_logic_vector(31 downto 0);
        sequencer_gpio_o : in  std_logic_vector(31 downto 0);
        sequencer_gpio_t : in  std_logic_vector(31 downto 0);

        -- DMA flags
        dma_flags : in std_logic_vector(31 downto 0);

        -- PS GPIO
        ps_gpio_i : out std_logic_vector(90 downto 0);
        ps_gpio_o : in  std_logic_vector(90 downto 0);
        ps_gpio_t : in  std_logic_vector(90 downto 0);

        -- PS IRQ
        ps_irq0 : out std_logic;
        ps_irq1 : out std_logic;

        -- PS SPI0
        ps_spi0_sck_i  : out std_logic;
        ps_spi0_sck_o  : in  std_logic;
        ps_spi0_sck_t  : in  std_logic;

        ps_spi0_m_i    : out std_logic;
        ps_spi0_m_o    : in  std_logic;
        ps_spi0_mo_t   : in  std_logic;

        ps_spi0_s_i    : out std_logic;
        ps_spi0_s_o    : in  std_logic;
        ps_spi0_so_t   : in  std_logic;

        ps_spi0_ssn_i  : out std_logic;
        ps_spi0_ssn_o  : in  std_logic;
        ps_spi0_ss1n_o : in  std_logic;
        ps_spi0_ss2n_o : in  std_logic;
        ps_spi0_ssn_t  : in  std_logic;

        -- PS SPI1
        ps_spi1_sck_i  : out std_logic;
        ps_spi1_sck_o  : in  std_logic;
        ps_spi1_sck_t  : in  std_logic;

        ps_spi1_m_i    : out std_logic;
        ps_spi1_m_o    : in  std_logic;
        ps_spi1_mo_t   : in  std_logic;
        
        ps_spi1_s_i    : out std_logic;
        ps_spi1_s_o    : in  std_logic;
        ps_spi1_so_t   : in  std_logic;

        ps_spi1_ssn_i  : out std_logic;
        ps_spi1_ssn_o  : in  std_logic;
        ps_spi1_ss1n_o : in  std_logic;
        ps_spi1_ss2n_o : in  std_logic;
        ps_spi1_ssn_t  : in  std_logic;

        -- AXI UART0
        uart0_rx       : out std_logic;
        uart0_tx       : in  std_logic;
        uart0_ctsn     : out std_logic;
        uart0_dcdn     : out std_logic;
        uart0_dsrn     : out std_logic;
        uart0_dtrn     : in  std_logic;

        -- AXI UART1
        uart1_rx       : out std_logic;
        uart1_tx       : in  std_logic;
        uart1_ctsn     : out std_logic;
        uart1_dcdn     : out std_logic;
        uart1_dsrn     : out std_logic;
        uart1_dtrn     : in  std_logic;

        -- AXI UART2
        uart2_rx       : out std_logic;
        uart2_tx       : in  std_logic;
        uart2_ctsn     : out std_logic;
        uart2_dcdn     : out std_logic;
        uart2_dsrn     : out std_logic;
        uart2_dtrn     : in  std_logic;

        -- AXI UART3
        uart3_rx       : out std_logic;
        uart3_tx       : in  std_logic;
        uart3_ctsn     : out std_logic;
        uart3_dcdn     : out std_logic;
        uart3_dsrn     : out std_logic;
        uart3_dtrn     : in  std_logic;

        -- AXI I2C0
        i2c0_sda_i     : out std_logic;
        i2c0_sda_o     : in  std_logic;
        i2c0_sda_t     : in  std_logic;
        i2c0_scl_i     : out std_logic;
        i2c0_scl_o     : in  std_logic;
        i2c0_scl_t     : in  std_logic;

        -- AXI I2C1
        i2c1_sda_i     : out std_logic;
        i2c1_sda_o     : in  std_logic;
        i2c1_sda_t     : in  std_logic;
        i2c1_scl_i     : out std_logic;
        i2c1_scl_o     : in  std_logic;
        i2c1_scl_t     : in  std_logic;

        -- Pinmux slaves
        DDR4_C0_sys_rst      : out std_logic;
        DDR4_C1_sys_rst      : out std_logic;
        DDR4_C0_cal_complete : in  std_logic;
        DDR4_C1_cal_complete : in  std_logic;

        CLK104_sync          : out std_logic;
        CLK104_SPI_sel       : out std_logic_vector(1 downto 0);

        sequencer_nrst       : out std_logic;
        sequencer_done       : in  std_logic;

        -- Physical pins
        ADCIO            : inout std_logic_vector(15 downto 0);
        DACIO            : inout std_logic_vector(15 downto 0);
        IDT_8A34001_GPIO : inout std_logic_vector(15 downto 0);
        PMOD0            : inout std_logic_vector(7 downto 0);
        PMOD1            : inout std_logic_vector(7 downto 0)
    );

end acadia_pinmux;

architecture rtl of acadia_pinmux is 
     
    ATTRIBUTE X_INTERFACE_INFO : STRING;
    ATTRIBUTE X_INTERFACE_MODE : STRING;
    ATTRIBUTE X_INTERFACE_PARAMETER : STRING;

    -- AXI-lite configuration port
    ATTRIBUTE X_INTERFACE_INFO of s_axi_aclk      : SIGNAL is "xilinx.com:signal:clock:1.0 s_axi_aclk CLK";
    ATTRIBUTE X_INTERFACE_PARAMETER of s_axi_aclk : SIGNAL is "ASSOCIATED_BUSIF s_axi";
    
    ATTRIBUTE X_INTERFACE_INFO of s_axi_awaddr  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi AWADDR";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_awvalid : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi AWVALID";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_awready : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi AWREADY";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_wdata   : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi WDATA";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_wstrb   : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi WSTRB";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_wvalid  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi WVALID";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_wready  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi WREADY";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_bresp   : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi BRESP";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_bvalid  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi BVALID";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_bready  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi BREADY";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_araddr  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi ARADDR";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_arvalid : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi ARVALID";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_arready : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi ARREADY";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_rdata   : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi RDATA";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_rresp   : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi RRESP";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_rvalid  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi RVALID";
    ATTRIBUTE X_INTERFACE_INFO of s_axi_rready  : SIGNAL is "xilinx.com:interface:aximm:1.0 s_axi RREADY";
    ATTRIBUTE X_INTERFACE_PARAMETER of s_axi_awaddr: SIGNAL is "PROTOCOL AXI4LITE";

    -- Sequencer GPIO interface
    ATTRIBUTE X_INTERFACE_INFO of sequencer_gpio_i : SIGNAL is "xilinx.com:interface:gpio_rtl:1.0 sequencer_gpio TRI_I";
    ATTRIBUTE X_INTERFACE_INFO of sequencer_gpio_o : SIGNAL is "xilinx.com:interface:gpio_rtl:1.0 sequencer_gpio TRI_O";
    ATTRIBUTE X_INTERFACE_INFO of sequencer_gpio_t : SIGNAL is "xilinx.com:interface:gpio_rtl:1.0 sequencer_gpio TRI_T";
    ATTRIBUTE X_INTERFACE_MODE of sequencer_gpio_i : SIGNAL is "Slave";

    -- PS GPIO interface
    ATTRIBUTE X_INTERFACE_INFO of ps_gpio_i : SIGNAL is "xilinx.com:interface:gpio_rtl:1.0 ps_gpio TRI_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_gpio_o : SIGNAL is "xilinx.com:interface:gpio_rtl:1.0 ps_gpio TRI_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_gpio_t : SIGNAL is "xilinx.com:interface:gpio_rtl:1.0 ps_gpio TRI_T";
    ATTRIBUTE X_INTERFACE_MODE of ps_gpio_i : SIGNAL is "Slave";

    -- PS SPI0 interface
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_sck_i : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SCK_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_sck_o : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SCK_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_sck_t : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SCK_T";

    -- MOSI is IO0
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_m_o  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 IO0_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_s_i  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 IO0_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_mo_t : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 IO0_T";

    -- MISO is IO1
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_m_i  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 IO1_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_s_o  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 IO1_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_so_t : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 IO1_T";

    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_ssn_i  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SS_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_ssn_o  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SS_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_ss1n_o : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SS1_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_ss2n_o : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SS2_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi0_ssn_t  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi0 SS_T";
    
    ATTRIBUTE X_INTERFACE_MODE of ps_spi0_sck_i : SIGNAL is "Slave";

    -- PS SPI1
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_sck_i : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SCK_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_sck_o : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SCK_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_sck_t : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SCK_T";

    -- MOSI is IO0
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_m_o  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 IO0_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_s_i  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 IO0_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_mo_t : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 IO0_T";

    -- MISO is IO1
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_m_i  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 IO1_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_s_o  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 IO1_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_so_t : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 IO1_T";

    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_ssn_i  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SS_I";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_ssn_o : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SS_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_ss1n_o : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SS1_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_ss2n_o : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SS2_O";
    ATTRIBUTE X_INTERFACE_INFO of ps_spi1_ssn_t  : SIGNAL is "xilinx.com:interface:spi_rtl:1.0 ps_spi1 SS_T";
    
    ATTRIBUTE X_INTERFACE_MODE of ps_spi1_sck_i : SIGNAL is "Slave";

    -- UART0
    ATTRIBUTE X_INTERFACE_INFO of uart0_rx  : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart0 RxD";
    ATTRIBUTE X_INTERFACE_INFO of uart0_tx : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart0 TxD";
    ATTRIBUTE X_INTERFACE_INFO of uart0_ctsn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart0 CTSn";
    ATTRIBUTE X_INTERFACE_INFO of uart0_dcdn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart0 DCDn";
    ATTRIBUTE X_INTERFACE_INFO of uart0_dsrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart0 DSRn";
    ATTRIBUTE X_INTERFACE_INFO of uart0_dtrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart0 DTRn";
    ATTRIBUTE X_INTERFACE_MODE of uart0_rx  : SIGNAL is "Slave";

    -- UART1
    ATTRIBUTE X_INTERFACE_INFO of uart1_rx  : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart1 RxD";
    ATTRIBUTE X_INTERFACE_INFO of uart1_tx : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart1 TxD";
    ATTRIBUTE X_INTERFACE_INFO of uart1_ctsn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart1 CTSn";
    ATTRIBUTE X_INTERFACE_INFO of uart1_dcdn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart1 DCDn";
    ATTRIBUTE X_INTERFACE_INFO of uart1_dsrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart1 DSRn";
    ATTRIBUTE X_INTERFACE_INFO of uart1_dtrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart1 DTRn";
    ATTRIBUTE X_INTERFACE_MODE of uart1_rx  : SIGNAL is "Slave";

    -- UART0
    ATTRIBUTE X_INTERFACE_INFO of uart2_rx  : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart2 RxD";
    ATTRIBUTE X_INTERFACE_INFO of uart2_tx : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart2 TxD";
    ATTRIBUTE X_INTERFACE_INFO of uart2_ctsn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart2 CTSn";
    ATTRIBUTE X_INTERFACE_INFO of uart2_dcdn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart2 DCDn";
    ATTRIBUTE X_INTERFACE_INFO of uart2_dsrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart2 DSRn";
    ATTRIBUTE X_INTERFACE_INFO of uart2_dtrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart2 DTRn";
    ATTRIBUTE X_INTERFACE_MODE of uart2_rx  : SIGNAL is "Slave";

    -- UART0
    ATTRIBUTE X_INTERFACE_INFO of uart3_rx  : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart3 RxD";
    ATTRIBUTE X_INTERFACE_INFO of uart3_tx : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart3 TxD";
    ATTRIBUTE X_INTERFACE_INFO of uart3_ctsn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart3 CTSn";
    ATTRIBUTE X_INTERFACE_INFO of uart3_dcdn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart3 DCDn";
    ATTRIBUTE X_INTERFACE_INFO of uart3_dsrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart3 DSRn";
    ATTRIBUTE X_INTERFACE_INFO of uart3_dtrn : SIGNAL is "xilinx.com:interface:uart_rtl:1.0 uart3 DTRn";
    ATTRIBUTE X_INTERFACE_MODE of uart3_rx  : SIGNAL is "Slave";

    -- I2C0
    ATTRIBUTE X_INTERFACE_INFO of i2c0_sda_i  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c0 SDA_I";
    ATTRIBUTE X_INTERFACE_INFO of i2c0_sda_o  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c0 SDA_O";
    ATTRIBUTE X_INTERFACE_INFO of i2c0_sda_t  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c0 SDA_T";
    ATTRIBUTE X_INTERFACE_INFO of i2c0_scl_i  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c0 SCL_I";
    ATTRIBUTE X_INTERFACE_INFO of i2c0_scl_o  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c0 SCL_O";
    ATTRIBUTE X_INTERFACE_INFO of i2c0_scl_t  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c0 SCL_T";
    ATTRIBUTE X_INTERFACE_MODE of i2c0_sda_i  : SIGNAL is "Slave";

    -- I2C1
    ATTRIBUTE X_INTERFACE_INFO of i2c1_sda_i  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c1 SDA_I";
    ATTRIBUTE X_INTERFACE_INFO of i2c1_sda_o  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c1 SDA_O";
    ATTRIBUTE X_INTERFACE_INFO of i2c1_sda_t  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c1 SDA_T";
    ATTRIBUTE X_INTERFACE_INFO of i2c1_scl_i  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c1 SCL_I";
    ATTRIBUTE X_INTERFACE_INFO of i2c1_scl_o  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c1 SCL_O";
    ATTRIBUTE X_INTERFACE_INFO of i2c1_scl_t  : SIGNAL is "xilinx.com:interface:iic_rtl:1.0 i2c1 SCL_T";
    ATTRIBUTE X_INTERFACE_MODE of i2c1_sda_i  : SIGNAL is "Slave";

    signal axi_regs_in  : std_logic_vector(1023 downto 0);
    signal axi_regs_out : std_logic_vector(1023 downto 0);

    -- IOBUF interface signals
    signal adcio_buf_i : std_logic_vector(31 downto 0);
    signal adcio_buf_o : std_logic_vector(31 downto 0);
    signal adcio_buf_t : std_logic_vector(31 downto 0);

    signal dacio_buf_i : std_logic_vector(31 downto 0);
    signal dacio_buf_o : std_logic_vector(31 downto 0);
    signal dacio_buf_t : std_logic_vector(31 downto 0);

    signal pmod0_buf_i : std_logic_vector(7 downto 0);
    signal pmod0_buf_o : std_logic_vector(7 downto 0);
    signal pmod0_buf_t : std_logic_vector(7 downto 0);

    signal pmod1_buf_i : std_logic_vector(7 downto 0);
    signal pmod1_buf_o : std_logic_vector(7 downto 0);
    signal pmod1_buf_t : std_logic_vector(7 downto 0);

    -- multiplexer select signals
    alias DACIO0_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(3 downto 0);
    alias DACIO0_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(7 downto 4);
    alias DACIO1_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(11 downto 8);
    alias DACIO1_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(15 downto 12);
    alias DACIO2_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(19 downto 16);
    alias DACIO2_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(23 downto 20);
    alias DACIO3_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(27 downto 24);
    alias DACIO3_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(31 downto 28);
    alias DACIO4_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(35 downto 32);
    alias DACIO4_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(39 downto 36);
    alias DACIO5_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(43 downto 40);
    alias DACIO5_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(47 downto 44);
    alias DACIO6_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(51 downto 48);
    alias DACIO6_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(55 downto 52);
    alias DACIO7_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(59 downto 56);
    alias DACIO7_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(63 downto 60);
    alias DACIO8_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(67 downto 64);
    alias DACIO8_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(71 downto 68);
    alias DACIO9_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(75 downto 72);
    alias DACIO9_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(79 downto 76);
    alias DACIO10_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(83 downto 80);
    alias DACIO10_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(87 downto 84);
    alias DACIO11_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(91 downto 88);
    alias DACIO11_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(95 downto 92);
    alias DACIO12_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(99 downto 96);
    alias DACIO12_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(103 downto 100);
    alias DACIO13_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(107 downto 104);
    alias DACIO13_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(111 downto 108);
    alias DACIO14_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(115 downto 112);
    alias DACIO14_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(119 downto 116);
    alias DACIO15_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(123 downto 120);
    alias DACIO15_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(127 downto 124);

    alias ADCIO0_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(3+128 downto 0+128);
    alias ADCIO0_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(7+128 downto 4+128);
    alias ADCIO1_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(11+128 downto 8+128);
    alias ADCIO1_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(15+128 downto 12+128);
    alias ADCIO2_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(19+128 downto 16+128);
    alias ADCIO2_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(23+128 downto 20+128);
    alias ADCIO3_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(27+128 downto 24+128);
    alias ADCIO3_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(31+128 downto 28+128);
    alias ADCIO4_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(35+128 downto 32+128);
    alias ADCIO4_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(39+128 downto 36+128);
    alias ADCIO5_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(43+128 downto 40+128);
    alias ADCIO5_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(47+128 downto 44+128);
    alias ADCIO6_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(51+128 downto 48+128);
    alias ADCIO6_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(55+128 downto 52+128);
    alias ADCIO7_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(59+128 downto 56+128);
    alias ADCIO7_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(63+128 downto 60+128);
    alias ADCIO8_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(67+128 downto 64+128);
    alias ADCIO8_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(71+128 downto 68+128);
    alias ADCIO9_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(75+128 downto 72+128);
    alias ADCIO9_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(79+128 downto 76+128);
    alias ADCIO10_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(83+128 downto 80+128);
    alias ADCIO10_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(87+128 downto 84+128);
    alias ADCIO11_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(91+128 downto 88+128);
    alias ADCIO11_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(95+128 downto 92+128);
    alias ADCIO12_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(99+128 downto 96+128);
    alias ADCIO12_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(103+128 downto 100+128);
    alias ADCIO13_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(107+128 downto 104+128);
    alias ADCIO13_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(111+128 downto 108+128);
    alias ADCIO14_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(115+128 downto 112+128);
    alias ADCIO14_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(119+128 downto 116+128);
    alias ADCIO15_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(123+128 downto 120+128);
    alias ADCIO15_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(127+128 downto 124+128);
    
    alias PMOD0_0_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(3+256 downto 0+256);
    alias PMOD0_0_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(7+256 downto 4+256);
    alias PMOD0_1_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(11+256 downto 8+256);
    alias PMOD0_1_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(15+256 downto 12+256);
    alias PMOD0_2_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(19+256 downto 16+256);
    alias PMOD0_2_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(23+256 downto 20+256);
    alias PMOD0_3_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(27+256 downto 24+256);
    alias PMOD0_3_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(31+256 downto 28+256);
    alias PMOD0_4_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(35+256 downto 32+256);
    alias PMOD0_4_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(39+256 downto 36+256);
    alias PMOD0_5_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(43+256 downto 40+256);
    alias PMOD0_5_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(47+256 downto 44+256);
    alias PMOD0_6_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(51+256 downto 48+256);
    alias PMOD0_6_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(55+256 downto 52+256);
    alias PMOD0_7_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(59+256 downto 56+256);
    alias PMOD0_7_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(63+256 downto 60+256);

    alias PMOD1_0_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(3+320 downto 0+320);
    alias PMOD1_0_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(7+320 downto 4+320);
    alias PMOD1_1_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(11+320 downto 8+320);
    alias PMOD1_1_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(15+320 downto 12+320);
    alias PMOD1_2_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(19+320 downto 16+320);
    alias PMOD1_2_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(23+320 downto 20+320);
    alias PMOD1_3_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(27+320 downto 24+320);
    alias PMOD1_3_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(31+320 downto 28+320);
    alias PMOD1_4_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(35+320 downto 32+320);
    alias PMOD1_4_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(39+320 downto 36+320);
    alias PMOD1_5_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(43+320 downto 40+320);
    alias PMOD1_5_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(47+320 downto 44+320);
    alias PMOD1_6_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(51+320 downto 48+320);
    alias PMOD1_6_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(55+320 downto 52+320);
    alias PMOD1_7_function_sel : std_logic_vector(3 downto 0) is axi_regs_out(59+320 downto 56+320);
    alias PMOD1_7_dma_flag_sel : std_logic_vector(3 downto 0) is axi_regs_out(63+320 downto 60+320);
    
    -- GPIO input multiplexing
    -- we don't actually need these aliases but we'll keep them written here because it helps keep track of register usage
    alias sequencer_gpio0_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(2+384 downto 0+384);
    alias sequencer_gpio1_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(10+384 downto 8+384);
    alias sequencer_gpio2_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(18+384 downto 16+384);
    alias sequencer_gpio3_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(26+384 downto 24+384);
    alias sequencer_gpio4_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(34+384 downto 32+384);
    alias sequencer_gpio5_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(42+384 downto 40+384);
    alias sequencer_gpio6_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(50+384 downto 48+384);
    alias sequencer_gpio7_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(58+384 downto 56+384);
    alias sequencer_gpio8_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(66+384 downto 64+384);
    alias sequencer_gpio9_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(74+384 downto 72+384);
    alias sequencer_gpio10_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(82+384 downto 80+384);
    alias sequencer_gpio11_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(90+384 downto 88+384);
    alias sequencer_gpio12_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(98+384 downto 96+384);
    alias sequencer_gpio13_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(106+384 downto 104+384);
    alias sequencer_gpio14_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(114+384 downto 112+384);
    alias sequencer_gpio15_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(122+384 downto 120+384);
    alias sequencer_gpio16_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(130+384 downto 128+384);
    alias sequencer_gpio17_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(138+384 downto 136+384);
    alias sequencer_gpio18_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(146+384 downto 144+384);
    alias sequencer_gpio19_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(154+384 downto 152+384);
    alias sequencer_gpio20_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(162+384 downto 160+384);
    alias sequencer_gpio21_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(170+384 downto 168+384);
    alias sequencer_gpio22_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(178+384 downto 176+384);
    alias sequencer_gpio23_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(186+384 downto 184+384);
    alias sequencer_gpio24_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(194+384 downto 192+384);
    alias sequencer_gpio25_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(202+384 downto 200+384);
    alias sequencer_gpio26_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(210+384 downto 208+384);
    alias sequencer_gpio27_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(218+384 downto 216+384);
    alias sequencer_gpio28_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(226+384 downto 224+384);
    alias sequencer_gpio29_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(234+384 downto 232+384);
    alias sequencer_gpio30_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(242+384 downto 240+384);
    alias sequencer_gpio31_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(250+384 downto 248+384);

    alias ps_gpio0_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(2+640 downto 0+640);
    alias ps_gpio1_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(10+640 downto 8+640);
    alias ps_gpio2_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(18+640 downto 16+640);
    alias ps_gpio3_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(26+640 downto 24+640);
    alias ps_gpio4_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(34+640 downto 32+640);
    alias ps_gpio5_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(42+640 downto 40+640);
    alias ps_gpio6_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(50+640 downto 48+640);
    alias ps_gpio7_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(58+640 downto 56+640);
    alias ps_gpio8_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(66+640 downto 64+640);
    alias ps_gpio9_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(74+640 downto 72+640);
    alias ps_gpio10_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(82+640 downto 80+640);
    alias ps_gpio11_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(90+640 downto 88+640);
    alias ps_gpio12_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(98+640 downto 96+640);
    alias ps_gpio13_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(106+640 downto 104+640);
    alias ps_gpio14_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(114+640 downto 112+640);
    alias ps_gpio15_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(122+640 downto 120+640);
    alias ps_gpio16_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(130+640 downto 128+640);
    alias ps_gpio17_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(138+640 downto 136+640);
    alias ps_gpio18_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(146+640 downto 144+640);
    alias ps_gpio19_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(154+640 downto 152+640);
    alias ps_gpio20_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(162+640 downto 160+640);
    alias ps_gpio21_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(170+640 downto 168+640);
    alias ps_gpio22_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(178+640 downto 176+640);
    alias ps_gpio23_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(186+640 downto 184+640);
    alias ps_gpio24_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(194+640 downto 192+640);
    alias ps_gpio25_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(202+640 downto 200+640);
    alias ps_gpio26_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(210+640 downto 208+640);
    alias ps_gpio27_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(218+640 downto 216+640);
    alias ps_gpio28_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(226+640 downto 224+640);
    alias ps_gpio29_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(234+640 downto 232+640);
    alias ps_gpio30_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(242+640 downto 240+640);
    alias ps_gpio31_in_sel : std_logic_vector(2 downto 0) is axi_regs_out(250+640 downto 248+640);

    -- Peripheral input multiplexing
    alias uart0_rx_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+256+640 downto 0+256+640);
    alias uart1_rx_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+8+256+640 downto 8+256+640);
    alias uart2_rx_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+16+256+640 downto 16+256+640);
    alias uart3_rx_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+24+256+640 downto 24+256+640);
    
    alias i2c0_sda_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+32+256+640 downto 32+256+640);
    alias i2c0_scl_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+40+256+640 downto 40+256+640);
    alias i2c1_sda_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+48+256+640 downto 48+256+640);
    alias i2c1_scl_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+56+256+640 downto 56+256+640);

    alias ps_spi0_sck_in_sel  : std_logic_vector(5 downto 0) is axi_regs_out(5+64+256+640 downto 64+256+640);
    alias ps_spi0_mosi_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+72+256+640 downto 72+256+640);
    alias ps_spi0_miso_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+80+256+640 downto 80+256+640);
    alias ps_spi0_ssn_in_sel  : std_logic_vector(5 downto 0) is axi_regs_out(5+88+256+640 downto 88+256+640);
    alias ps_spi1_sck_in_sel  : std_logic_vector(5 downto 0) is axi_regs_out(5+96+256+640 downto 96+256+640);
    alias ps_spi1_mosi_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+104+256+640 downto 104+256+640);
    alias ps_spi1_miso_in_sel : std_logic_vector(5 downto 0) is axi_regs_out(5+112+256+640 downto 112+256+640);
    alias ps_spi1_ssn_in_sel  : std_logic_vector(5 downto 0) is axi_regs_out(5+120+256+640 downto 120+256+640);

    
begin    

    regs_inst: entity work.acadia_axi_lite_regs
        generic map (
            N_REGS => 32,
            AXI_ADDRESS_BITS => AXI_ADDRESS_BITS
        )
        port map (
            s_axi_aclk    => s_axi_aclk,
            s_axi_aresetn => s_axi_aresetn,
            
            s_axi_awaddr  => s_axi_awaddr,
            s_axi_awvalid => s_axi_awvalid,
            s_axi_awready => s_axi_awready,
            s_axi_wdata   => s_axi_wdata,
            s_axi_wstrb   => s_axi_wstrb,
            s_axi_wvalid  => s_axi_wvalid,
            s_axi_wready  => s_axi_wready,
            s_axi_bresp   => s_axi_bresp,
            s_axi_bvalid  => s_axi_bvalid,
            s_axi_bready  => s_axi_bready,
            s_axi_araddr  => s_axi_araddr,
            s_axi_arready => s_axi_arready,
            s_axi_arvalid => s_axi_arvalid,
            s_axi_rdata   => s_axi_rdata,
            s_axi_rresp   => s_axi_rresp,
            s_axi_rvalid  => s_axi_rvalid,
            s_axi_rready  => s_axi_rready,

            -- Register interface
            regs_out      => axi_regs_out,
            regs_in       => axi_regs_in
        );

    -- Static connections
    sequencer_nrst <= ps_gpio_o(89);
    ps_gpio_i(88) <= sequencer_done;

    CLK104_sync <= ps_gpio_o(86);
    CLK104_SPI_sel <= ps_gpio_o(85 downto 84);
    
    DDR4_C0_sys_rst <= ps_gpio_o(83);
    DDR4_C1_sys_rst <= ps_gpio_o(82);
    ps_gpio_i(81) <= DDR4_C0_cal_complete;
    ps_gpio_i(80) <= DDR4_C1_cal_complete;

    axi_regs_in <= (others => '0');

    -- DACIO function sel
    dacio_buf_i(0) <= '0'                 when DACIO0_function_sel = x"0" else
                      '0'                 when DACIO0_function_sel = x"1" else
                      '1'                 when DACIO0_function_sel = x"2" else
                      sequencer_gpio_o(0) when DACIO0_function_sel = x"3" else
                      ps_gpio_o(0)        when DACIO0_function_sel = x"4" else
                      ps_spi0_sck_o       when DACIO0_function_sel = x"5" else
                      '0'                 when DACIO0_function_sel = x"6" else
                      i2c0_sda_o          when DACIO0_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO0_dma_flag_sel))) when DACIO0_function_sel = x"8" else
                      '0';

    dacio_buf_t(0) <= '1'                 when DACIO0_function_sel = x"0" else
                      '0'                 when DACIO0_function_sel = x"1" else
                      '0'                 when DACIO0_function_sel = x"2" else
                      sequencer_gpio_t(0) when DACIO0_function_sel = x"3" else
                      ps_gpio_t(0)        when DACIO0_function_sel = x"4" else
                      ps_spi0_sck_t       when DACIO0_function_sel = x"5" else
                      '1'                 when DACIO0_function_sel = x"6" else
                      i2c0_sda_t          when DACIO0_function_sel = x"7" else
                      '0'                 when DACIO0_function_sel = x"8" else
                      '1';

    dacio_buf_i(1) <= '0'                 when DACIO1_function_sel = x"0" else
                      '0'                 when DACIO1_function_sel = x"1" else
                      '1'                 when DACIO1_function_sel = x"2" else
                      sequencer_gpio_o(1) when DACIO1_function_sel = x"3" else
                      ps_gpio_o(1)        when DACIO1_function_sel = x"4" else
                      ps_spi0_m_o         when DACIO1_function_sel = x"5" else
                      uart0_tx            when DACIO1_function_sel = x"6" else
                      i2c0_scl_o          when DACIO1_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO1_dma_flag_sel))) when DACIO1_function_sel = x"8" else
                      '0';

    dacio_buf_t(1) <= '1'                 when DACIO1_function_sel = x"0" else
                      '0'                 when DACIO1_function_sel = x"1" else
                      '0'                 when DACIO1_function_sel = x"2" else
                      sequencer_gpio_t(1) when DACIO1_function_sel = x"3" else
                      ps_gpio_t(1)        when DACIO1_function_sel = x"4" else
                      ps_spi0_mo_t        when DACIO1_function_sel = x"5" else
                      '0'                 when DACIO1_function_sel = x"6" else
                      i2c0_scl_t          when DACIO1_function_sel = x"7" else
                      '0'                 when DACIO1_function_sel = x"8" else
                      '1';

    dacio_buf_i(2) <= '0'                 when DACIO2_function_sel = x"0" else
                      '0'                 when DACIO2_function_sel = x"1" else
                      '1'                 when DACIO2_function_sel = x"2" else
                      sequencer_gpio_o(2) when DACIO2_function_sel = x"3" else
                      ps_gpio_o(2)        when DACIO2_function_sel = x"4" else
                      ps_spi0_s_o         when DACIO2_function_sel = x"5" else
                      '0'                 when DACIO2_function_sel = x"6" else
                      i2c1_sda_o          when DACIO2_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO2_dma_flag_sel))) when DACIO2_function_sel = x"8" else
                      '0';

    dacio_buf_t(2) <= '1'                 when DACIO2_function_sel = x"0" else
                      '0'                 when DACIO2_function_sel = x"1" else
                      '0'                 when DACIO2_function_sel = x"2" else
                      sequencer_gpio_t(2) when DACIO2_function_sel = x"3" else
                      ps_gpio_t(2)        when DACIO2_function_sel = x"4" else
                      ps_spi0_so_t        when DACIO2_function_sel = x"5" else
                      '1'                 when DACIO2_function_sel = x"6" else
                      i2c1_sda_t          when DACIO2_function_sel = x"7" else
                      '0'                 when DACIO2_function_sel = x"8" else
                      '1';

    dacio_buf_i(3) <= '0'                 when DACIO3_function_sel = x"0" else
                      '0'                 when DACIO3_function_sel = x"1" else
                      '1'                 when DACIO3_function_sel = x"2" else
                      sequencer_gpio_o(3) when DACIO3_function_sel = x"3" else
                      ps_gpio_o(3)        when DACIO3_function_sel = x"4" else
                      ps_spi0_ssn_o       when DACIO3_function_sel = x"5" else
                      uart1_tx            when DACIO3_function_sel = x"6" else
                      i2c1_scl_o          when DACIO3_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO3_dma_flag_sel))) when DACIO3_function_sel = x"8" else
                      '0';

    dacio_buf_t(3) <= '1'                 when DACIO3_function_sel = x"0" else
                      '0'                 when DACIO3_function_sel = x"1" else
                      '0'                 when DACIO3_function_sel = x"2" else
                      sequencer_gpio_t(3) when DACIO3_function_sel = x"3" else
                      ps_gpio_t(3)        when DACIO3_function_sel = x"4" else
                      ps_spi0_ssn_t       when DACIO3_function_sel = x"5" else
                      '0'                 when DACIO3_function_sel = x"6" else
                      i2c1_scl_t          when DACIO3_function_sel = x"7" else
                      '0'                 when DACIO3_function_sel = x"8" else
                      '1';

    dacio_buf_i(4) <= '0'                 when DACIO4_function_sel = x"0" else
                      '0'                 when DACIO4_function_sel = x"1" else
                      '1'                 when DACIO4_function_sel = x"2" else
                      sequencer_gpio_o(4) when DACIO4_function_sel = x"3" else
                      ps_gpio_o(4)        when DACIO4_function_sel = x"4" else
                      ps_spi0_ss1n_o      when DACIO4_function_sel = x"5" else
                      '0'                 when DACIO4_function_sel = x"6" else
                      i2c0_sda_o          when DACIO4_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO4_dma_flag_sel))) when DACIO4_function_sel = x"8" else
                      '0';

    dacio_buf_t(4) <= '1'                 when DACIO4_function_sel = x"0" else
                      '0'                 when DACIO4_function_sel = x"1" else
                      '0'                 when DACIO4_function_sel = x"2" else
                      sequencer_gpio_t(4) when DACIO4_function_sel = x"3" else
                      ps_gpio_t(4)        when DACIO4_function_sel = x"4" else
                      '0'                 when DACIO4_function_sel = x"5" else
                      '1'                 when DACIO4_function_sel = x"6" else
                      i2c0_sda_t          when DACIO4_function_sel = x"7" else
                      '0'                 when DACIO4_function_sel = x"8" else
                      '1';

    dacio_buf_i(5) <= '0'                 when DACIO5_function_sel = x"0" else
                      '0'                 when DACIO5_function_sel = x"1" else
                      '1'                 when DACIO5_function_sel = x"2" else
                      sequencer_gpio_o(5) when DACIO5_function_sel = x"3" else
                      ps_gpio_o(5)        when DACIO5_function_sel = x"4" else
                      ps_spi0_ss2n_o      when DACIO5_function_sel = x"5" else
                      uart2_tx            when DACIO5_function_sel = x"6" else
                      i2c0_scl_o          when DACIO5_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO5_dma_flag_sel))) when DACIO5_function_sel = x"8" else
                      '0';

    dacio_buf_t(5) <= '1'                 when DACIO5_function_sel = x"0" else
                      '0'                 when DACIO5_function_sel = x"1" else
                      '0'                 when DACIO5_function_sel = x"2" else
                      sequencer_gpio_t(5) when DACIO5_function_sel = x"3" else
                      ps_gpio_t(5)        when DACIO5_function_sel = x"4" else
                      '0'                 when DACIO5_function_sel = x"5" else
                      '0'                 when DACIO5_function_sel = x"6" else
                      i2c0_scl_t          when DACIO5_function_sel = x"7" else
                      '0'                 when DACIO5_function_sel = x"8" else
                      '1';

    dacio_buf_i(6) <= '0'                 when DACIO6_function_sel = x"0" else
                      '0'                 when DACIO6_function_sel = x"1" else
                      '1'                 when DACIO6_function_sel = x"2" else
                      sequencer_gpio_o(6) when DACIO6_function_sel = x"3" else
                      ps_gpio_o(6)        when DACIO6_function_sel = x"4" else
                      '0'                 when DACIO6_function_sel = x"5" else
                      '0'                 when DACIO6_function_sel = x"6" else
                      i2c1_sda_o          when DACIO6_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO6_dma_flag_sel))) when DACIO6_function_sel = x"8" else
                      '0';
                
    dacio_buf_t(6) <= '1'                 when DACIO6_function_sel = x"0" else
                      '0'                 when DACIO6_function_sel = x"1" else
                      '0'                 when DACIO6_function_sel = x"2" else
                      sequencer_gpio_t(6) when DACIO6_function_sel = x"3" else
                      ps_gpio_t(6)        when DACIO6_function_sel = x"4" else
                      '1'                 when DACIO6_function_sel = x"5" else
                      '1'                 when DACIO6_function_sel = x"6" else
                      i2c1_sda_t          when DACIO6_function_sel = x"7" else
                      '0'                 when DACIO6_function_sel = x"8" else
                      '1';

    dacio_buf_i(7) <= '0'                 when DACIO7_function_sel = x"0" else
                      '0'                 when DACIO7_function_sel = x"1" else
                      '1'                 when DACIO7_function_sel = x"2" else
                      sequencer_gpio_o(7) when DACIO7_function_sel = x"3" else
                      ps_gpio_o(7)        when DACIO7_function_sel = x"4" else
                      '0'                 when DACIO7_function_sel = x"5" else
                      uart3_tx            when DACIO7_function_sel = x"6" else
                      i2c1_scl_o          when DACIO7_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO7_dma_flag_sel))) when DACIO7_function_sel = x"8" else
                      '0';

    dacio_buf_t(7) <= '1'                 when DACIO7_function_sel = x"0" else
                      '0'                 when DACIO7_function_sel = x"1" else
                      '0'                 when DACIO7_function_sel = x"2" else
                      sequencer_gpio_t(7) when DACIO7_function_sel = x"3" else
                      ps_gpio_t(7)        when DACIO7_function_sel = x"4" else
                      '1'                 when DACIO7_function_sel = x"5" else
                      '0'                 when DACIO7_function_sel = x"6" else
                      i2c1_scl_t          when DACIO7_function_sel = x"7" else
                      '0'                 when DACIO7_function_sel = x"8" else
                      '1';

    dacio_buf_i(8) <= '0'                 when DACIO8_function_sel = x"0" else
                      '0'                 when DACIO8_function_sel = x"1" else
                      '1'                 when DACIO8_function_sel = x"2" else
                      sequencer_gpio_o(8) when DACIO8_function_sel = x"3" else
                      ps_gpio_o(8)        when DACIO8_function_sel = x"4" else
                      ps_spi1_sck_o       when DACIO8_function_sel = x"5" else
                      '0'                 when DACIO8_function_sel = x"6" else
                      i2c0_sda_o          when DACIO8_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO8_dma_flag_sel))) when DACIO8_function_sel = x"8" else
                      '0';

    dacio_buf_t(8) <= '1'                 when DACIO8_function_sel = x"0" else
                      '0'                 when DACIO8_function_sel = x"1" else
                      '0'                 when DACIO8_function_sel = x"2" else
                      sequencer_gpio_t(8) when DACIO8_function_sel = x"3" else
                      ps_gpio_t(8)        when DACIO8_function_sel = x"4" else
                      ps_spi1_sck_t       when DACIO8_function_sel = x"5" else
                      '1'                 when DACIO8_function_sel = x"6" else
                      i2c0_sda_t          when DACIO8_function_sel = x"7" else
                      '0'                 when DACIO8_function_sel = x"8" else
                      '1';

    dacio_buf_i(9) <= '0'                 when DACIO9_function_sel = x"0" else
                      '0'                 when DACIO9_function_sel = x"1" else
                      '1'                 when DACIO9_function_sel = x"2" else
                      sequencer_gpio_o(9) when DACIO9_function_sel = x"3" else
                      ps_gpio_o(9)        when DACIO9_function_sel = x"4" else
                      ps_spi1_m_o         when DACIO9_function_sel = x"5" else
                      uart0_tx            when DACIO9_function_sel = x"6" else
                      i2c0_scl_o          when DACIO9_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO9_dma_flag_sel))) when DACIO9_function_sel = x"8" else
                      '0';

    dacio_buf_t(9) <= '1'                 when DACIO9_function_sel = x"0" else
                      '0'                 when DACIO9_function_sel = x"1" else
                      '0'                 when DACIO9_function_sel = x"2" else
                      sequencer_gpio_t(9) when DACIO9_function_sel = x"3" else
                      ps_gpio_t(9)        when DACIO9_function_sel = x"4" else
                      ps_spi1_mo_t        when DACIO9_function_sel = x"5" else
                      '0'                 when DACIO9_function_sel = x"6" else
                      i2c0_scl_t          when DACIO9_function_sel = x"7" else
                      '0'                 when DACIO9_function_sel = x"8" else
                      '1';

    dacio_buf_i(10) <= '0'                 when DACIO10_function_sel = x"0" else
                      '0'                  when DACIO10_function_sel = x"1" else
                      '1'                  when DACIO10_function_sel = x"2" else
                      sequencer_gpio_o(10) when DACIO10_function_sel = x"3" else
                      ps_gpio_o(10)        when DACIO10_function_sel = x"4" else
                      ps_spi1_s_o          when DACIO10_function_sel = x"5" else
                      '0'                  when DACIO10_function_sel = x"6" else
                      i2c1_sda_o           when DACIO10_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO10_dma_flag_sel))) when DACIO10_function_sel = x"8" else
                      '0';

    dacio_buf_t(10) <= '1'                 when DACIO10_function_sel = x"0" else
                      '0'                  when DACIO10_function_sel = x"1" else
                      '0'                  when DACIO10_function_sel = x"2" else
                      sequencer_gpio_t(10) when DACIO10_function_sel = x"3" else
                      ps_gpio_t(10)        when DACIO10_function_sel = x"4" else
                      ps_spi1_so_t         when DACIO10_function_sel = x"5" else
                      '1'                  when DACIO10_function_sel = x"6" else
                      i2c1_sda_t           when DACIO10_function_sel = x"7" else
                      '0'                  when DACIO10_function_sel = x"8" else
                      '1';

    dacio_buf_i(11) <= '0'                 when DACIO11_function_sel = x"0" else
                      '0'                  when DACIO11_function_sel = x"1" else
                      '1'                  when DACIO11_function_sel = x"2" else
                      sequencer_gpio_o(11) when DACIO11_function_sel = x"3" else
                      ps_gpio_o(11)        when DACIO11_function_sel = x"4" else
                      ps_spi1_ssn_o        when DACIO11_function_sel = x"5" else
                      uart1_tx             when DACIO11_function_sel = x"6" else
                      i2c1_scl_o           when DACIO11_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO11_dma_flag_sel))) when DACIO11_function_sel = x"8" else
                      '0';

    dacio_buf_t(11) <= '1'                 when DACIO11_function_sel = x"0" else
                      '0'                  when DACIO11_function_sel = x"1" else
                      '0'                  when DACIO11_function_sel = x"2" else
                      sequencer_gpio_t(11) when DACIO11_function_sel = x"3" else
                      ps_gpio_t(11)        when DACIO11_function_sel = x"4" else
                      ps_spi1_ssn_t        when DACIO11_function_sel = x"5" else
                      '0'                  when DACIO11_function_sel = x"6" else
                      i2c1_scl_t           when DACIO11_function_sel = x"7" else
                      '0'                  when DACIO11_function_sel = x"8" else
                      '1';

    dacio_buf_i(12) <= '0'                 when DACIO12_function_sel = x"0" else
                      '0'                  when DACIO12_function_sel = x"1" else
                      '1'                  when DACIO12_function_sel = x"2" else
                      sequencer_gpio_o(12) when DACIO12_function_sel = x"3" else
                      ps_gpio_o(12)        when DACIO12_function_sel = x"4" else
                      ps_spi1_ss1n_o       when DACIO12_function_sel = x"5" else
                      '0'                  when DACIO12_function_sel = x"6" else
                      i2c0_sda_o           when DACIO12_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO12_dma_flag_sel))) when DACIO12_function_sel = x"8" else
                      '0';

    dacio_buf_t(12) <= '1'                 when DACIO12_function_sel = x"0" else
                      '0'                  when DACIO12_function_sel = x"1" else
                      '0'                  when DACIO12_function_sel = x"2" else
                      sequencer_gpio_t(12) when DACIO12_function_sel = x"3" else
                      ps_gpio_t(12)        when DACIO12_function_sel = x"4" else
                      '0'                  when DACIO12_function_sel = x"5" else
                      '1'                  when DACIO12_function_sel = x"6" else
                      i2c0_sda_t           when DACIO12_function_sel = x"7" else
                      '0'                  when DACIO12_function_sel = x"8" else
                      '1';

    dacio_buf_i(13) <= '0'                 when DACIO13_function_sel = x"0" else
                      '0'                  when DACIO13_function_sel = x"1" else
                      '1'                  when DACIO13_function_sel = x"2" else
                      sequencer_gpio_o(13) when DACIO13_function_sel = x"3" else
                      ps_gpio_o(13)        when DACIO13_function_sel = x"4" else
                      ps_spi1_ss2n_o       when DACIO13_function_sel = x"5" else
                      uart2_tx             when DACIO13_function_sel = x"6" else
                      i2c0_scl_o           when DACIO13_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO13_dma_flag_sel))) when DACIO13_function_sel = x"8" else
                      '0';

    dacio_buf_t(13) <= '1'                 when DACIO13_function_sel = x"0" else
                      '0'                  when DACIO13_function_sel = x"1" else
                      '0'                  when DACIO13_function_sel = x"2" else
                      sequencer_gpio_t(13) when DACIO13_function_sel = x"3" else
                      ps_gpio_t(13)        when DACIO13_function_sel = x"4" else
                      '0'                  when DACIO13_function_sel = x"5" else
                      '0'                  when DACIO13_function_sel = x"6" else
                      i2c0_scl_t           when DACIO13_function_sel = x"7" else
                      '0'                  when DACIO13_function_sel = x"8" else
                      '1';

    dacio_buf_i(14) <= '0'                 when DACIO14_function_sel = x"0" else
                      '0'                  when DACIO14_function_sel = x"1" else
                      '1'                  when DACIO14_function_sel = x"2" else
                      sequencer_gpio_o(14) when DACIO14_function_sel = x"3" else
                      ps_gpio_o(14)        when DACIO14_function_sel = x"4" else
                      '0'                  when DACIO14_function_sel = x"5" else
                      '0'                  when DACIO14_function_sel = x"6" else
                      i2c1_sda_o           when DACIO14_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO14_dma_flag_sel))) when DACIO14_function_sel = x"8" else
                      '0';

    dacio_buf_t(14) <= '1'                 when DACIO14_function_sel = x"0" else
                      '0'                  when DACIO14_function_sel = x"1" else
                      '0'                  when DACIO14_function_sel = x"2" else
                      sequencer_gpio_t(14) when DACIO14_function_sel = x"3" else
                      ps_gpio_t(14)        when DACIO14_function_sel = x"4" else
                      '1'                  when DACIO14_function_sel = x"5" else
                      '1'                  when DACIO14_function_sel = x"6" else
                      i2c1_sda_t           when DACIO14_function_sel = x"7" else
                      '0'                  when DACIO14_function_sel = x"8" else
                      '1';

    dacio_buf_i(15) <= '0'                 when DACIO15_function_sel = x"0" else
                      '0'                  when DACIO15_function_sel = x"1" else
                      '1'                  when DACIO15_function_sel = x"2" else
                      sequencer_gpio_o(15) when DACIO15_function_sel = x"3" else
                      ps_gpio_o(15)        when DACIO15_function_sel = x"4" else
                      '0'                  when DACIO15_function_sel = x"5" else
                      uart3_tx             when DACIO15_function_sel = x"6" else
                      i2c1_scl_o           when DACIO15_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(DACIO15_dma_flag_sel))) when DACIO15_function_sel = x"8" else
                      '0';

    dacio_buf_t(15) <= '1'                 when DACIO15_function_sel = x"0" else
                      '0'                  when DACIO15_function_sel = x"1" else
                      '0'                  when DACIO15_function_sel = x"2" else
                      sequencer_gpio_t(15) when DACIO15_function_sel = x"3" else
                      ps_gpio_t(15)        when DACIO15_function_sel = x"4" else
                      '1'                  when DACIO15_function_sel = x"5" else
                      '0'                  when DACIO15_function_sel = x"6" else
                      i2c1_scl_t           when DACIO15_function_sel = x"7" else
                      '0'                  when DACIO15_function_sel = x"8" else
                      '1';

    -- ADCIO function sel
    adcio_buf_i(0) <= '0'                 when ADCIO0_function_sel = x"0" else
                      '0'                 when ADCIO0_function_sel = x"1" else
                      '1'                 when ADCIO0_function_sel = x"2" else
                      sequencer_gpio_o(16) when ADCIO0_function_sel = x"3" else
                      ps_gpio_o(16)        when ADCIO0_function_sel = x"4" else
                      ps_spi0_sck_o       when ADCIO0_function_sel = x"5" else
                      '0'                 when ADCIO0_function_sel = x"6" else
                      i2c0_sda_o          when ADCIO0_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO0_dma_flag_sel))) when ADCIO0_function_sel = x"8" else
                      '0';

    adcio_buf_t(0) <= '1'                 when ADCIO0_function_sel = x"0" else
                      '0'                 when ADCIO0_function_sel = x"1" else
                      '0'                 when ADCIO0_function_sel = x"2" else
                      sequencer_gpio_t(16) when ADCIO0_function_sel = x"3" else
                      ps_gpio_t(16)        when ADCIO0_function_sel = x"4" else
                      ps_spi0_sck_t       when ADCIO0_function_sel = x"5" else
                      '1'                 when ADCIO0_function_sel = x"6" else
                      i2c0_sda_t          when ADCIO0_function_sel = x"7" else
                      '0'                 when ADCIO0_function_sel = x"8" else
                      '1';

    adcio_buf_i(1) <= '0'                 when ADCIO1_function_sel = x"0" else
                      '0'                 when ADCIO1_function_sel = x"1" else
                      '1'                 when ADCIO1_function_sel = x"2" else
                      sequencer_gpio_o(17) when ADCIO1_function_sel = x"3" else
                      ps_gpio_o(17)        when ADCIO1_function_sel = x"4" else
                      ps_spi0_m_o         when ADCIO1_function_sel = x"5" else
                      uart0_tx            when ADCIO1_function_sel = x"6" else
                      i2c0_scl_o          when ADCIO1_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO1_dma_flag_sel))) when ADCIO1_function_sel = x"8" else
                      '0';

    adcio_buf_t(1) <= '1'                 when ADCIO1_function_sel = x"0" else
                      '0'                 when ADCIO1_function_sel = x"1" else
                      '0'                 when ADCIO1_function_sel = x"2" else
                      sequencer_gpio_t(17) when ADCIO1_function_sel = x"3" else
                      ps_gpio_t(17)        when ADCIO1_function_sel = x"4" else
                      ps_spi0_mo_t        when ADCIO1_function_sel = x"5" else
                      '0'                 when ADCIO1_function_sel = x"6" else
                      i2c0_scl_t          when ADCIO1_function_sel = x"7" else
                      '0'                 when ADCIO1_function_sel = x"8" else
                      '1';

    adcio_buf_i(2) <= '0'                 when ADCIO2_function_sel = x"0" else
                      '0'                 when ADCIO2_function_sel = x"1" else
                      '1'                 when ADCIO2_function_sel = x"2" else
                      sequencer_gpio_o(18) when ADCIO2_function_sel = x"3" else
                      ps_gpio_o(18)        when ADCIO2_function_sel = x"4" else
                      ps_spi0_s_o         when ADCIO2_function_sel = x"5" else
                      '0'                 when ADCIO2_function_sel = x"6" else
                      i2c1_sda_o          when ADCIO2_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO2_dma_flag_sel))) when ADCIO2_function_sel = x"8" else
                      '0';

    adcio_buf_t(2) <= '1'                 when ADCIO2_function_sel = x"0" else
                      '0'                 when ADCIO2_function_sel = x"1" else
                      '0'                 when ADCIO2_function_sel = x"2" else
                      sequencer_gpio_t(18) when ADCIO2_function_sel = x"3" else
                      ps_gpio_t(18)        when ADCIO2_function_sel = x"4" else
                      ps_spi0_so_t        when ADCIO2_function_sel = x"5" else
                      '1'                 when ADCIO2_function_sel = x"6" else
                      i2c1_sda_t          when ADCIO2_function_sel = x"7" else
                      '0'                 when ADCIO2_function_sel = x"8" else
                      '1';

    adcio_buf_i(3) <= '0'                 when ADCIO3_function_sel = x"0" else
                      '0'                 when ADCIO3_function_sel = x"1" else
                      '1'                 when ADCIO3_function_sel = x"2" else
                      sequencer_gpio_o(19) when ADCIO3_function_sel = x"3" else
                      ps_gpio_o(19)        when ADCIO3_function_sel = x"4" else
                      ps_spi0_ssn_o       when ADCIO3_function_sel = x"5" else
                      uart1_tx            when ADCIO3_function_sel = x"6" else
                      i2c1_scl_o          when ADCIO3_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO3_dma_flag_sel))) when ADCIO3_function_sel = x"8" else
                      '0';

    adcio_buf_t(3) <= '1'                 when ADCIO3_function_sel = x"0" else
                      '0'                 when ADCIO3_function_sel = x"1" else
                      '0'                 when ADCIO3_function_sel = x"2" else
                      sequencer_gpio_t(19) when ADCIO3_function_sel = x"3" else
                      ps_gpio_t(19)        when ADCIO3_function_sel = x"4" else
                      ps_spi0_ssn_t       when ADCIO3_function_sel = x"5" else
                      '0'                 when ADCIO3_function_sel = x"6" else
                      i2c1_scl_t          when ADCIO3_function_sel = x"7" else
                      '0'                 when ADCIO3_function_sel = x"8" else
                      '1';

    adcio_buf_i(4) <= '0'                 when ADCIO4_function_sel = x"0" else
                      '0'                 when ADCIO4_function_sel = x"1" else
                      '1'                 when ADCIO4_function_sel = x"2" else
                      sequencer_gpio_o(20) when ADCIO4_function_sel = x"3" else
                      ps_gpio_o(20)        when ADCIO4_function_sel = x"4" else
                      ps_spi0_ss1n_o      when ADCIO4_function_sel = x"5" else
                      '0'                 when ADCIO4_function_sel = x"6" else
                      i2c0_sda_o          when ADCIO4_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO4_dma_flag_sel))) when ADCIO4_function_sel = x"8" else
                      '0';

    adcio_buf_t(4) <= '1'                 when ADCIO4_function_sel = x"0" else
                      '0'                 when ADCIO4_function_sel = x"1" else
                      '0'                 when ADCIO4_function_sel = x"2" else
                      sequencer_gpio_t(20) when ADCIO4_function_sel = x"3" else
                      ps_gpio_t(20)        when ADCIO4_function_sel = x"4" else
                      '0'                 when ADCIO4_function_sel = x"5" else
                      '1'                 when ADCIO4_function_sel = x"6" else
                      i2c0_sda_t          when ADCIO4_function_sel = x"7" else
                      '0'                 when ADCIO4_function_sel = x"8" else
                      '1';

    adcio_buf_i(5) <= '0'                 when ADCIO5_function_sel = x"0" else
                      '0'                 when ADCIO5_function_sel = x"1" else
                      '1'                 when ADCIO5_function_sel = x"2" else
                      sequencer_gpio_o(21) when ADCIO5_function_sel = x"3" else
                      ps_gpio_o(21)        when ADCIO5_function_sel = x"4" else
                      ps_spi0_ss2n_o      when ADCIO5_function_sel = x"5" else
                      uart2_tx            when ADCIO5_function_sel = x"6" else
                      i2c0_scl_o          when ADCIO5_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO5_dma_flag_sel))) when ADCIO5_function_sel = x"8" else
                      '0';

    adcio_buf_t(5) <= '1'                 when ADCIO5_function_sel = x"0" else
                      '0'                 when ADCIO5_function_sel = x"1" else
                      '0'                 when ADCIO5_function_sel = x"2" else
                      sequencer_gpio_t(21) when ADCIO5_function_sel = x"3" else
                      ps_gpio_t(21)        when ADCIO5_function_sel = x"4" else
                      '0'                 when ADCIO5_function_sel = x"5" else
                      '0'                 when ADCIO5_function_sel = x"6" else
                      i2c0_scl_t          when ADCIO5_function_sel = x"7" else
                      '0'                 when ADCIO5_function_sel = x"8" else
                      '1';

    adcio_buf_i(6) <= '0'                 when ADCIO6_function_sel = x"0" else
                      '0'                 when ADCIO6_function_sel = x"1" else
                      '1'                 when ADCIO6_function_sel = x"2" else
                      sequencer_gpio_o(22) when ADCIO6_function_sel = x"3" else
                      ps_gpio_o(22)        when ADCIO6_function_sel = x"4" else
                      '0'                 when ADCIO6_function_sel = x"5" else
                      '0'                 when ADCIO6_function_sel = x"6" else
                      i2c1_sda_o          when ADCIO6_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO6_dma_flag_sel))) when ADCIO6_function_sel = x"8" else
                      '0';
                
    adcio_buf_t(6) <= '1'                 when ADCIO6_function_sel = x"0" else
                      '0'                 when ADCIO6_function_sel = x"1" else
                      '0'                 when ADCIO6_function_sel = x"2" else
                      sequencer_gpio_t(22) when ADCIO6_function_sel = x"3" else
                      ps_gpio_t(22)        when ADCIO6_function_sel = x"4" else
                      '1'                 when ADCIO6_function_sel = x"5" else
                      '1'                 when ADCIO6_function_sel = x"6" else
                      i2c1_sda_t          when ADCIO6_function_sel = x"7" else
                      '0'                 when ADCIO6_function_sel = x"8" else
                      '1';

    adcio_buf_i(7) <= '0'                 when ADCIO7_function_sel = x"0" else
                      '0'                 when ADCIO7_function_sel = x"1" else
                      '1'                 when ADCIO7_function_sel = x"2" else
                      sequencer_gpio_o(23) when ADCIO7_function_sel = x"3" else
                      ps_gpio_o(23)        when ADCIO7_function_sel = x"4" else
                      '0'                 when ADCIO7_function_sel = x"5" else
                      uart3_tx            when ADCIO7_function_sel = x"6" else
                      i2c1_scl_o          when ADCIO7_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO7_dma_flag_sel))) when ADCIO7_function_sel = x"8" else
                      '0';

    adcio_buf_t(7) <= '1'                 when ADCIO7_function_sel = x"0" else
                      '0'                 when ADCIO7_function_sel = x"1" else
                      '0'                 when ADCIO7_function_sel = x"2" else
                      sequencer_gpio_t(23) when ADCIO7_function_sel = x"3" else
                      ps_gpio_t(23)        when ADCIO7_function_sel = x"4" else
                      '1'                 when ADCIO7_function_sel = x"5" else
                      '0'                 when ADCIO7_function_sel = x"6" else
                      i2c1_scl_t          when ADCIO7_function_sel = x"7" else
                      '0'                 when ADCIO7_function_sel = x"8" else
                      '1';

    adcio_buf_i(8) <= '0'                 when ADCIO8_function_sel = x"0" else
                      '0'                 when ADCIO8_function_sel = x"1" else
                      '1'                 when ADCIO8_function_sel = x"2" else
                      sequencer_gpio_o(24) when ADCIO8_function_sel = x"3" else
                      ps_gpio_o(24)        when ADCIO8_function_sel = x"4" else
                      ps_spi1_sck_o       when ADCIO8_function_sel = x"5" else
                      '0'                 when ADCIO8_function_sel = x"6" else
                      i2c0_sda_o          when ADCIO8_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO8_dma_flag_sel))) when ADCIO8_function_sel = x"8" else
                      '0';

    adcio_buf_t(8) <= '1'                 when ADCIO8_function_sel = x"0" else
                      '0'                 when ADCIO8_function_sel = x"1" else
                      '0'                 when ADCIO8_function_sel = x"2" else
                      sequencer_gpio_t(24) when ADCIO8_function_sel = x"3" else
                      ps_gpio_t(24)        when ADCIO8_function_sel = x"4" else
                      ps_spi1_sck_t       when ADCIO8_function_sel = x"5" else
                      '1'                 when ADCIO8_function_sel = x"6" else
                      i2c0_sda_t          when ADCIO8_function_sel = x"7" else
                      '0'                 when ADCIO8_function_sel = x"8" else
                      '1';

    adcio_buf_i(9) <= '0'                 when ADCIO9_function_sel = x"0" else
                      '0'                 when ADCIO9_function_sel = x"1" else
                      '1'                 when ADCIO9_function_sel = x"2" else
                      sequencer_gpio_o(25) when ADCIO9_function_sel = x"3" else
                      ps_gpio_o(25)        when ADCIO9_function_sel = x"4" else
                      ps_spi1_m_o         when ADCIO9_function_sel = x"5" else
                      uart0_tx            when ADCIO9_function_sel = x"6" else
                      i2c0_scl_o          when ADCIO9_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO9_dma_flag_sel))) when ADCIO9_function_sel = x"8" else
                      '0';

    adcio_buf_t(9) <= '1'                 when ADCIO9_function_sel = x"0" else
                      '0'                 when ADCIO9_function_sel = x"1" else
                      '0'                 when ADCIO9_function_sel = x"2" else
                      sequencer_gpio_t(25) when ADCIO9_function_sel = x"3" else
                      ps_gpio_t(25)        when ADCIO9_function_sel = x"4" else
                      ps_spi1_mo_t        when ADCIO9_function_sel = x"5" else
                      '0'                 when ADCIO9_function_sel = x"6" else
                      i2c0_scl_t          when ADCIO9_function_sel = x"7" else
                      '0'                 when ADCIO9_function_sel = x"8" else
                      '1';

    adcio_buf_i(10) <= '0'                 when ADCIO10_function_sel = x"0" else
                      '0'                  when ADCIO10_function_sel = x"1" else
                      '1'                  when ADCIO10_function_sel = x"2" else
                      sequencer_gpio_o(26) when ADCIO10_function_sel = x"3" else
                      ps_gpio_o(26)        when ADCIO10_function_sel = x"4" else
                      ps_spi1_s_o          when ADCIO10_function_sel = x"5" else
                      '0'                  when ADCIO10_function_sel = x"6" else
                      i2c1_sda_o           when ADCIO10_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO10_dma_flag_sel))) when ADCIO10_function_sel = x"8" else
                      '0';

    adcio_buf_t(10) <= '1'                 when ADCIO10_function_sel = x"0" else
                      '0'                  when ADCIO10_function_sel = x"1" else
                      '0'                  when ADCIO10_function_sel = x"2" else
                      sequencer_gpio_t(26) when ADCIO10_function_sel = x"3" else
                      ps_gpio_t(26)        when ADCIO10_function_sel = x"4" else
                      ps_spi1_so_t         when ADCIO10_function_sel = x"5" else
                      '1'                  when ADCIO10_function_sel = x"6" else
                      i2c1_sda_t           when ADCIO10_function_sel = x"7" else
                      '0'                  when ADCIO10_function_sel = x"8" else
                      '1';

    adcio_buf_i(11) <= '0'                 when ADCIO11_function_sel = x"0" else
                      '0'                  when ADCIO11_function_sel = x"1" else
                      '1'                  when ADCIO11_function_sel = x"2" else
                      sequencer_gpio_o(27) when ADCIO11_function_sel = x"3" else
                      ps_gpio_o(27)        when ADCIO11_function_sel = x"4" else
                      ps_spi1_ssn_o        when ADCIO11_function_sel = x"5" else
                      uart1_tx             when ADCIO11_function_sel = x"6" else
                      i2c1_scl_o           when ADCIO11_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO11_dma_flag_sel))) when ADCIO11_function_sel = x"8" else
                      '0';

    adcio_buf_t(11) <= '1'                 when ADCIO11_function_sel = x"0" else
                      '0'                  when ADCIO11_function_sel = x"1" else
                      '0'                  when ADCIO11_function_sel = x"2" else
                      sequencer_gpio_t(27) when ADCIO11_function_sel = x"3" else
                      ps_gpio_t(27)        when ADCIO11_function_sel = x"4" else
                      ps_spi1_ssn_t        when ADCIO11_function_sel = x"5" else
                      '0'                  when ADCIO11_function_sel = x"6" else
                      i2c1_scl_t           when ADCIO11_function_sel = x"7" else
                      '0'                  when ADCIO11_function_sel = x"8" else
                      '1';

    adcio_buf_i(12) <= '0'                 when ADCIO12_function_sel = x"0" else
                      '0'                  when ADCIO12_function_sel = x"1" else
                      '1'                  when ADCIO12_function_sel = x"2" else
                      sequencer_gpio_o(28) when ADCIO12_function_sel = x"3" else
                      ps_gpio_o(28)        when ADCIO12_function_sel = x"4" else
                      ps_spi1_ss1n_o       when ADCIO12_function_sel = x"5" else
                      '0'                  when ADCIO12_function_sel = x"6" else
                      i2c0_sda_o           when ADCIO12_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO12_dma_flag_sel))) when ADCIO12_function_sel = x"8" else
                      '0';

    adcio_buf_t(12) <= '1'                 when ADCIO12_function_sel = x"0" else
                      '0'                  when ADCIO12_function_sel = x"1" else
                      '0'                  when ADCIO12_function_sel = x"2" else
                      sequencer_gpio_t(28) when ADCIO12_function_sel = x"3" else
                      ps_gpio_t(28)        when ADCIO12_function_sel = x"4" else
                      '0'                  when ADCIO12_function_sel = x"5" else
                      '1'                  when ADCIO12_function_sel = x"6" else
                      i2c0_sda_t           when ADCIO12_function_sel = x"7" else
                      '0'                  when ADCIO12_function_sel = x"8" else
                      '1';

    adcio_buf_i(13) <= '0'                 when ADCIO13_function_sel = x"0" else
                      '0'                  when ADCIO13_function_sel = x"1" else
                      '1'                  when ADCIO13_function_sel = x"2" else
                      sequencer_gpio_o(29) when ADCIO13_function_sel = x"3" else
                      ps_gpio_o(29)        when ADCIO13_function_sel = x"4" else
                      ps_spi1_ss2n_o       when ADCIO13_function_sel = x"5" else
                      uart2_tx             when ADCIO13_function_sel = x"6" else
                      i2c0_scl_o           when ADCIO13_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO13_dma_flag_sel))) when ADCIO13_function_sel = x"8" else
                      '0';

    adcio_buf_t(13) <= '1'                 when ADCIO13_function_sel = x"0" else
                      '0'                  when ADCIO13_function_sel = x"1" else
                      '0'                  when ADCIO13_function_sel = x"2" else
                      sequencer_gpio_t(29) when ADCIO13_function_sel = x"3" else
                      ps_gpio_t(29)        when ADCIO13_function_sel = x"4" else
                      '0'                  when ADCIO13_function_sel = x"5" else
                      '0'                  when ADCIO13_function_sel = x"6" else
                      i2c0_scl_t           when ADCIO13_function_sel = x"7" else
                      '0'                  when ADCIO13_function_sel = x"8" else
                      '1';

    adcio_buf_i(14) <= '0'                 when ADCIO14_function_sel = x"0" else
                      '0'                  when ADCIO14_function_sel = x"1" else
                      '1'                  when ADCIO14_function_sel = x"2" else
                      sequencer_gpio_o(30) when ADCIO14_function_sel = x"3" else
                      ps_gpio_o(30)        when ADCIO14_function_sel = x"4" else
                      '0'                  when ADCIO14_function_sel = x"5" else
                      '0'                  when ADCIO14_function_sel = x"6" else
                      i2c1_sda_o           when ADCIO14_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO14_dma_flag_sel))) when ADCIO14_function_sel = x"8" else
                      '0';

    adcio_buf_t(14) <= '1'                 when ADCIO14_function_sel = x"0" else
                      '0'                  when ADCIO14_function_sel = x"1" else
                      '0'                  when ADCIO14_function_sel = x"2" else
                      sequencer_gpio_t(30) when ADCIO14_function_sel = x"3" else
                      ps_gpio_t(30)        when ADCIO14_function_sel = x"4" else
                      '1'                  when ADCIO14_function_sel = x"5" else
                      '1'                  when ADCIO14_function_sel = x"6" else
                      i2c1_sda_t           when ADCIO14_function_sel = x"7" else
                      '0'                  when ADCIO14_function_sel = x"8" else
                      '1';

    adcio_buf_i(15) <= '0'                 when ADCIO15_function_sel = x"0" else
                      '0'                  when ADCIO15_function_sel = x"1" else
                      '1'                  when ADCIO15_function_sel = x"2" else
                      sequencer_gpio_o(31) when ADCIO15_function_sel = x"3" else
                      ps_gpio_o(31)        when ADCIO15_function_sel = x"4" else
                      '0'                  when ADCIO15_function_sel = x"5" else
                      uart3_tx             when ADCIO15_function_sel = x"6" else
                      i2c1_scl_o           when ADCIO15_function_sel = x"7" else
                      dma_flags(to_integer(unsigned(ADCIO15_dma_flag_sel))) when ADCIO15_function_sel = x"8" else
                      '0';

    adcio_buf_t(15) <= '1'                 when ADCIO15_function_sel = x"0" else
                      '0'                  when ADCIO15_function_sel = x"1" else
                      '0'                  when ADCIO15_function_sel = x"2" else
                      sequencer_gpio_t(31) when ADCIO15_function_sel = x"3" else
                      ps_gpio_t(31)        when ADCIO15_function_sel = x"4" else
                      '1'                  when ADCIO15_function_sel = x"5" else
                      '0'                  when ADCIO15_function_sel = x"6" else
                      i2c1_scl_t           when ADCIO15_function_sel = x"7" else
                      '0'                  when ADCIO15_function_sel = x"8" else
                      '1';


    -- Sequencer GPIO input multiplexing
    gpio_input_gen: for i in 31 downto 0 generate
        sequencer_gpio_i(i) <= '1'                   when axi_regs_out(2+(i*8)+384 downto 0+(i*8)+384) = "001" else
                               dacio_buf_o(i mod 16) when axi_regs_out(2+(i*8)+384 downto 0+(i*8)+384) = "100" else
                               adcio_buf_o(i mod 16) when axi_regs_out(2+(i*8)+384 downto 0+(i*8)+384) = "101" else
                               pmod0_buf_o(i mod 8)  when axi_regs_out(2+(i*8)+384 downto 0+(i*8)+384) = "110" else
                               pmod1_buf_o(i mod 8)  when axi_regs_out(2+(i*8)+384 downto 0+(i*8)+384) = "111" else
                               '0';

        ps_gpio_i(i) <= '1'                   when axi_regs_out(2+(i*8)+640 downto 0+(i*8)+640) = "001" else
                        dacio_buf_o(i mod 16) when axi_regs_out(2+(i*8)+640 downto 0+(i*8)+640) = "100" else
                        adcio_buf_o(i mod 16) when axi_regs_out(2+(i*8)+640 downto 0+(i*8)+640) = "101" else
                        pmod0_buf_o(i mod 8)  when axi_regs_out(2+(i*8)+640 downto 0+(i*8)+640) = "110" else
                        pmod1_buf_o(i mod 8)  when axi_regs_out(2+(i*8)+640 downto 0+(i*8)+640) = "111" else
                        '0';
    end generate gpio_input_gen;


    -- Peripheral input multiplexing
    uart0_rx <= '1'                                                            when uart0_rx_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(uart0_rx_in_sel(3 downto 0)))) when uart0_rx_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(uart0_rx_in_sel(3 downto 0)))) when uart0_rx_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(uart0_rx_in_sel(2 downto 0)))) when uart0_rx_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(uart0_rx_in_sel(2 downto 0)))) when uart0_rx_in_sel(5 downto 3) = "111" else
                '0';

    uart1_rx <= '1'                                                            when uart1_rx_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(uart1_rx_in_sel(3 downto 0)))) when uart1_rx_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(uart1_rx_in_sel(3 downto 0)))) when uart1_rx_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(uart1_rx_in_sel(2 downto 0)))) when uart1_rx_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(uart1_rx_in_sel(2 downto 0)))) when uart1_rx_in_sel(5 downto 3) = "111" else
                '0';

    uart2_rx <= '1'                                                            when uart2_rx_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(uart2_rx_in_sel(3 downto 0)))) when uart2_rx_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(uart2_rx_in_sel(3 downto 0)))) when uart2_rx_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(uart2_rx_in_sel(2 downto 0)))) when uart2_rx_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(uart2_rx_in_sel(2 downto 0)))) when uart2_rx_in_sel(5 downto 3) = "111" else
                '0';

    uart3_rx <= '1'                                                            when uart3_rx_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(uart3_rx_in_sel(3 downto 0)))) when uart3_rx_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(uart3_rx_in_sel(3 downto 0)))) when uart3_rx_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(uart3_rx_in_sel(2 downto 0)))) when uart3_rx_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(uart3_rx_in_sel(2 downto 0)))) when uart3_rx_in_sel(5 downto 3) = "111" else
                '0';

    i2c0_sda_i <= '1'                                                          when i2c0_sda_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(i2c0_sda_in_sel(3 downto 0)))) when i2c0_sda_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(i2c0_sda_in_sel(3 downto 0)))) when i2c0_sda_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(i2c0_sda_in_sel(2 downto 0)))) when i2c0_sda_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(i2c0_sda_in_sel(2 downto 0)))) when i2c0_sda_in_sel(5 downto 3) = "111" else
                '0';

    i2c0_scl_i <= '1'                                                          when i2c0_scl_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(i2c0_scl_in_sel(3 downto 0)))) when i2c0_scl_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(i2c0_scl_in_sel(3 downto 0)))) when i2c0_scl_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(i2c0_scl_in_sel(2 downto 0)))) when i2c0_scl_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(i2c0_scl_in_sel(2 downto 0)))) when i2c0_scl_in_sel(5 downto 3) = "111" else
                '0';

    i2c1_sda_i <= '1'                                                          when i2c1_sda_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(i2c1_sda_in_sel(3 downto 0)))) when i2c1_sda_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(i2c1_sda_in_sel(3 downto 0)))) when i2c1_sda_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(i2c1_sda_in_sel(2 downto 0)))) when i2c1_sda_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(i2c1_sda_in_sel(2 downto 0)))) when i2c1_sda_in_sel(5 downto 3) = "111" else
                '0';

    i2c1_scl_i <= '1'                                                          when i2c1_scl_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(i2c1_scl_in_sel(3 downto 0)))) when i2c1_scl_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(i2c1_scl_in_sel(3 downto 0)))) when i2c1_scl_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(i2c1_scl_in_sel(2 downto 0)))) when i2c1_scl_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(i2c1_scl_in_sel(2 downto 0)))) when i2c1_scl_in_sel(5 downto 3) = "111" else
                '0';

    ps_spi0_sck_i <= '1'                                                          when ps_spi0_sck_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi0_sck_in_sel(3 downto 0)))) when ps_spi0_sck_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi0_sck_in_sel(3 downto 0)))) when ps_spi0_sck_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi0_sck_in_sel(2 downto 0)))) when ps_spi0_sck_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi0_sck_in_sel(2 downto 0)))) when ps_spi0_sck_in_sel(5 downto 3) = "111" else
                '0';

    ps_spi0_s_i <= '1'                                                             when ps_spi0_mosi_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi0_mosi_in_sel(3 downto 0)))) when ps_spi0_mosi_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi0_mosi_in_sel(3 downto 0)))) when ps_spi0_mosi_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi0_mosi_in_sel(2 downto 0)))) when ps_spi0_mosi_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi0_mosi_in_sel(2 downto 0)))) when ps_spi0_mosi_in_sel(5 downto 3) = "111" else
                '0';

    ps_spi0_m_i <= '1'                                                             when ps_spi0_miso_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi0_miso_in_sel(3 downto 0)))) when ps_spi0_miso_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi0_miso_in_sel(3 downto 0)))) when ps_spi0_miso_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi0_miso_in_sel(2 downto 0)))) when ps_spi0_miso_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi0_miso_in_sel(2 downto 0)))) when ps_spi0_miso_in_sel(5 downto 3) = "111" else
                '0';

    ps_spi0_ssn_i <= '1'                                                          when ps_spi0_ssn_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi0_ssn_in_sel(3 downto 0)))) when ps_spi0_ssn_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi0_ssn_in_sel(3 downto 0)))) when ps_spi0_ssn_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi0_ssn_in_sel(2 downto 0)))) when ps_spi0_ssn_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi0_ssn_in_sel(2 downto 0)))) when ps_spi0_ssn_in_sel(5 downto 3) = "111" else
                '0';


    ps_spi1_sck_i <= '1'                                                          when ps_spi1_sck_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi1_sck_in_sel(3 downto 0)))) when ps_spi1_sck_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi1_sck_in_sel(3 downto 0)))) when ps_spi1_sck_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi1_sck_in_sel(2 downto 0)))) when ps_spi1_sck_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi1_sck_in_sel(2 downto 0)))) when ps_spi1_sck_in_sel(5 downto 3) = "111" else
                '0';

    ps_spi1_s_i <= '1'                                                             when ps_spi1_mosi_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi1_mosi_in_sel(3 downto 0)))) when ps_spi1_mosi_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi1_mosi_in_sel(3 downto 0)))) when ps_spi1_mosi_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi1_mosi_in_sel(2 downto 0)))) when ps_spi1_mosi_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi1_mosi_in_sel(2 downto 0)))) when ps_spi1_mosi_in_sel(5 downto 3) = "111" else
                '0';

    ps_spi1_m_i <= '1'                                                             when ps_spi1_miso_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi1_miso_in_sel(3 downto 0)))) when ps_spi1_miso_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi1_miso_in_sel(3 downto 0)))) when ps_spi1_miso_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi1_miso_in_sel(2 downto 0)))) when ps_spi1_miso_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi1_miso_in_sel(2 downto 0)))) when ps_spi1_miso_in_sel(5 downto 3) = "111" else
                '0';

    ps_spi1_ssn_i <= '1'                                                          when ps_spi1_ssn_in_sel = "000001" else
                dacio_buf_o(to_integer(unsigned(ps_spi1_ssn_in_sel(3 downto 0)))) when ps_spi1_ssn_in_sel(5 downto 4) = "01" else
                adcio_buf_o(to_integer(unsigned(ps_spi1_ssn_in_sel(3 downto 0)))) when ps_spi1_ssn_in_sel(5 downto 4) = "10" else
                pmod0_buf_o(to_integer(unsigned(ps_spi1_ssn_in_sel(2 downto 0)))) when ps_spi1_ssn_in_sel(5 downto 3) = "110" else
                pmod1_buf_o(to_integer(unsigned(ps_spi1_ssn_in_sel(2 downto 0)))) when ps_spi1_ssn_in_sel(5 downto 3) = "111" else
                '0';


    -- Generate the I/O buffers
    DACIO_buf_gen: for i in 15 downto 0 generate
        DACIO_buf: IOBUF port map(
            I => dacio_buf_i(i), 
            O => dacio_buf_o(i), 
            T => dacio_buf_t(i), 
            IO => DACIO(i)
        );
    end generate DACIO_buf_gen;

    ADCIO_buf_gen: for i in 15 downto 0 generate
        ADCIO_buf: IOBUF port map(
            I => adcio_buf_i(i), 
            O => adcio_buf_o(i), 
            T => adcio_buf_t(i), 
            IO => ADCIO(i)
        );
    end generate ADCIO_buf_gen;

    PMOD0_buf_gen: for i in 7 downto 0 generate
        PMOD0_buf: IOBUF port map(
            I => pmod0_buf_i(i), 
            O => pmod0_buf_o(i), 
            T => pmod0_buf_t(i), 
            IO => PMOD0(i)
        );
    end generate PMOD0_buf_gen;

    PMOD1_buf_gen: for i in 7 downto 0 generate
        PMOD1_buf: IOBUF port map(
            I => pmod1_buf_i(i), 
            O => pmod1_buf_o(i), 
            T => pmod1_buf_t(i), 
            IO => PMOD1(i)
        );
    end generate PMOD1_buf_gen;

    -- All PMODs tri-stated for now
    pmod0_buf_t <= (others => '1');
    pmod1_buf_t <= (others => '1');
    
end rtl;
